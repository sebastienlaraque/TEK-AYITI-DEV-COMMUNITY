from uuid import uuid4

import pytest

from contexts.identity.application import use_cases as uc
from contexts.identity.domain.model import (
    AccountInactive,
    Email,
    EmailAlreadyUsed,
    InvalidCredentials,
    LastAdminRequired,
    Role,
    User,
    UserStatus,
    WeakPassword,
)
from contexts.identity.domain.throttle import ThrottlePolicy
from contexts.identity.tests.fakes import (
    FakeResetTokens,
    InMemoryCounters,
    InMemoryUsers,
    PlainHasher,
    RecordingNotifier,
    RecordingRevoker,
)
from shared.application.testing import FakeClock, FakeUnitOfWork
from shared.domain.errors import NotFound, PermissionDenied, RateLimited, ValidationError

STRONG = "Kokoye-Lanmè-2026!"


@pytest.fixture
def users() -> InMemoryUsers:
    return InMemoryUsers()


def add(users: InMemoryUsers, email: str, role: Role = Role.STUDENT, status: UserStatus = UserStatus.ACTIVE) -> User:
    u = User(id=uuid4(), email=Email(email), full_name="Test User", role=role, status=status)
    users.add(u, f"h:{STRONG}")
    return u


class TestRegister:
    def test_creates_student_with_hashed_password(self, users: InMemoryUsers) -> None:
        u = uc.RegisterUser(users, PlainHasher(), FakeUnitOfWork()).execute(
            uc.RegisterCommand(email="New@Example.com", full_name="Jean Baptiste", password=STRONG))
        assert u.role is Role.STUDENT and u.email.value == "new@example.com"
        assert users.password_hash(u.id) == f"h:{STRONG}"

    def test_rejects_duplicate_email_case_insensitive(self, users: InMemoryUsers) -> None:
        add(users, "dup@example.com")
        with pytest.raises(EmailAlreadyUsed):
            uc.RegisterUser(users, PlainHasher(), FakeUnitOfWork()).execute(
                uc.RegisterCommand(email="DUP@example.com", full_name="Jean Baptiste", password=STRONG))

    def test_rejects_weak_password(self, users: InMemoryUsers) -> None:
        with pytest.raises(WeakPassword) as err:
            uc.RegisterUser(users, PlainHasher(), FakeUnitOfWork()).execute(
                uc.RegisterCommand(email="x@example.com", full_name="Jean Baptiste", password="short"))
        assert err.value.details["password"]


class TestAuthenticate:
    def make(self, users: InMemoryUsers, counters: InMemoryCounters, clock: FakeClock) -> uc.AuthenticateUser:
        return uc.AuthenticateUser(users, counters, PlainHasher(), clock, FakeUnitOfWork(), ThrottlePolicy(email_limit=3))

    def test_success_clears_failures(self, users: InMemoryUsers) -> None:
        add(users, "ana@example.com")
        counters, clock = InMemoryCounters(), FakeClock()
        auth = self.make(users, counters, clock)
        with pytest.raises(InvalidCredentials):
            auth.execute(uc.LoginCommand("ana@example.com", "wrong", "1.1.1.1"))
        assert counters.get("email:ana@example.com") is not None
        assert auth.execute(uc.LoginCommand("ANA@example.com", STRONG, "1.1.1.1")).email.value == "ana@example.com"
        assert counters.get("email:ana@example.com") is None

    def test_unknown_email_is_same_error(self, users: InMemoryUsers) -> None:
        with pytest.raises(InvalidCredentials):
            self.make(users, InMemoryCounters(), FakeClock()).execute(uc.LoginCommand("no@example.com", STRONG, "ip"))

    def test_malformed_email_counts_against_ip(self, users: InMemoryUsers) -> None:
        counters = InMemoryCounters()
        with pytest.raises(InvalidCredentials):
            self.make(users, counters, FakeClock()).execute(uc.LoginCommand("not-an-email", STRONG, "9.9.9.9"))
        assert counters.get("ip:9.9.9.9") is not None

    def test_locks_after_repeated_failures_even_with_right_password(self, users: InMemoryUsers) -> None:
        add(users, "ana@example.com")
        clock = FakeClock()
        auth = self.make(users, InMemoryCounters(), clock)
        for _ in range(3):
            with pytest.raises(InvalidCredentials):
                auth.execute(uc.LoginCommand("ana@example.com", "wrong", "ip"))
        with pytest.raises(RateLimited) as err:
            auth.execute(uc.LoginCommand("ana@example.com", STRONG, "ip"))
        assert err.value.details["retry_after"] > 0
        clock.advance(minutes=16)
        assert auth.execute(uc.LoginCommand("ana@example.com", STRONG, "ip"))

    def test_disabled_account_refused(self, users: InMemoryUsers) -> None:
        add(users, "off@example.com", status=UserStatus.DISABLED)
        with pytest.raises(AccountInactive):
            self.make(users, InMemoryCounters(), FakeClock()).execute(uc.LoginCommand("off@example.com", STRONG, "ip"))


class TestProfileAndPassword:
    def test_update_profile(self, users: InMemoryUsers) -> None:
        u = add(users, "a@example.com")
        out = uc.UpdateProfile(users, FakeUnitOfWork()).execute(uc.UpdateProfileCommand(u.id, bio="Hello"))
        assert out.bio == "Hello" and users.get(u.id).bio == "Hello"  # type: ignore[union-attr]

    def test_get_unknown_user(self, users: InMemoryUsers) -> None:
        with pytest.raises(NotFound):
            uc.GetUser(users).execute(uuid4())

    def test_change_password_requires_current_and_revokes(self, users: InMemoryUsers) -> None:
        u, rev = add(users, "a@example.com"), RecordingRevoker()
        use = uc.ChangePassword(users, PlainHasher(), rev, FakeUnitOfWork())
        with pytest.raises(InvalidCredentials):
            use.execute(u.id, "bad", "Another-Strong-Pass-9")
        use.execute(u.id, STRONG, "Another-Strong-Pass-9")
        assert users.password_hash(u.id) == "h:Another-Strong-Pass-9" and rev.revoked == [u.id]

    def test_reset_flow(self, users: InMemoryUsers) -> None:
        u, notifier, rev = add(users, "a@example.com"), RecordingNotifier(), RecordingRevoker()
        uc.RequestPasswordReset(users, FakeResetTokens(), notifier).execute("A@example.com")
        uc.RequestPasswordReset(users, FakeResetTokens(), notifier).execute("ghost@example.com")
        uc.RequestPasswordReset(users, FakeResetTokens(), notifier).execute("not an email")
        assert notifier.sent == [("a@example.com", f"tok-{u.id}")]
        reset = uc.ResetPassword(users, FakeResetTokens(), PlainHasher(), rev, FakeUnitOfWork())
        with pytest.raises(ValidationError):
            reset.execute(u.id, "forged", "Brand-New-Pass-77")
        reset.execute(u.id, f"tok-{u.id}", "Brand-New-Pass-77")
        assert users.password_hash(u.id) == "h:Brand-New-Pass-77" and rev.revoked == [u.id]


class TestAdministration:
    def test_only_admin_can_change_roles(self, users: InMemoryUsers) -> None:
        student, other = add(users, "s@example.com"), add(users, "o@example.com")
        with pytest.raises(PermissionDenied):
            uc.ChangeUserRole(users, RecordingRevoker(), FakeUnitOfWork()).execute(student.id, other.id, "admin")

    def test_promote_revokes_sessions(self, users: InMemoryUsers) -> None:
        admin, s = add(users, "ad@example.com", Role.ADMIN), add(users, "s@example.com")
        rev = RecordingRevoker()
        out = uc.ChangeUserRole(users, rev, FakeUnitOfWork()).execute(admin.id, s.id, "mentor")
        assert out.role is Role.MENTOR and rev.revoked == [s.id]

    def test_last_admin_cannot_be_demoted_or_disabled(self, users: InMemoryUsers) -> None:
        admin = add(users, "ad@example.com", Role.ADMIN)
        with pytest.raises(LastAdminRequired):
            uc.ChangeUserRole(users, RecordingRevoker(), FakeUnitOfWork()).execute(admin.id, admin.id, "student")
        with pytest.raises(LastAdminRequired):
            uc.ChangeUserStatus(users, RecordingRevoker(), FakeUnitOfWork()).execute(admin.id, admin.id, "disabled")

    def test_second_admin_can_be_demoted(self, users: InMemoryUsers) -> None:
        a1, a2 = add(users, "a1@example.com", Role.ADMIN), add(users, "a2@example.com", Role.ADMIN)
        out = uc.ChangeUserRole(users, RecordingRevoker(), FakeUnitOfWork()).execute(a1.id, a2.id, "student")
        assert out.role is Role.STUDENT

    def test_unknown_values_and_targets(self, users: InMemoryUsers) -> None:
        admin = add(users, "ad@example.com", Role.ADMIN)
        with pytest.raises(ValidationError):
            uc.ChangeUserRole(users, RecordingRevoker(), FakeUnitOfWork()).execute(admin.id, admin.id, "root")
        with pytest.raises(ValidationError):
            uc.ChangeUserStatus(users, RecordingRevoker(), FakeUnitOfWork()).execute(admin.id, admin.id, "zombie")
        with pytest.raises(NotFound):
            uc.ChangeUserStatus(users, RecordingRevoker(), FakeUnitOfWork()).execute(admin.id, uuid4(), "active")

    def test_list_users_admin_only(self, users: InMemoryUsers) -> None:
        admin, s = add(users, "ad@example.com", Role.ADMIN), add(users, "s@example.com")
        items, total = uc.ListUsers(users).execute(admin.id, role="student")
        assert total == 1 and items[0].id == s.id
        with pytest.raises(PermissionDenied):
            uc.ListUsers(users).execute(s.id)
        with pytest.raises(ValidationError):
            uc.ListUsers(users).execute(admin.id, role="root")
