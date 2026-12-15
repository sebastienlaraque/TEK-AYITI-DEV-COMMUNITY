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
from contexts.identity.domain.otp import EmailNotVerified, InvalidOtp
from contexts.identity.domain.throttle import ThrottlePolicy
from contexts.identity.tests.fakes import (
    InMemoryCounters,
    InMemoryOtps,
    InMemoryUsers,
    PlainHasher,
    RecordingNotifier,
    RecordingRevoker,
    SequentialCodes,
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


class Otp:
    """OtpService branché sur des doubles en mémoire, avec accès à l'horloge et aux e-mails envoyés."""

    def __init__(self, *, fail: bool = False) -> None:
        self.clock, self.notifier, self.otps = FakeClock(), RecordingNotifier(fail=fail), InMemoryOtps()
        self.service = uc.OtpService(self.otps, SequentialCodes(), self.notifier, self.clock, InMemoryCounters())


def register(users: InMemoryUsers, otp: Otp, email: str = "New@Example.com") -> uc.Registration:
    return uc.RegisterUser(users, PlainHasher(), FakeUnitOfWork(), otp.service).execute(
        uc.RegisterCommand(email=email, full_name="Jean Baptiste", password=STRONG))


class TestRegister:
    def test_creates_unverified_student_and_emails_a_code(self, users: InMemoryUsers) -> None:
        otp = Otp()
        r = register(users, otp)
        assert r.code_sent and r.user.role is Role.STUDENT and r.user.email.value == "new@example.com"
        assert users.password_hash(r.user.id) == f"h:{STRONG}"
        assert not users.get(r.user.id).email_verified  # type: ignore[union-attr]
        assert otp.notifier.sent == [("new@example.com", "verify_email", "100001")]

    def test_unverified_account_cannot_log_in(self, users: InMemoryUsers) -> None:
        register(users, Otp())
        auth = uc.AuthenticateUser(users, InMemoryCounters(), PlainHasher(), FakeClock(), FakeUnitOfWork())
        with pytest.raises(EmailNotVerified):
            auth.execute(uc.LoginCommand(email="new@example.com", password=STRONG, ip="1.1.1.1"))

    def test_verify_email_with_code(self, users: InMemoryUsers) -> None:
        otp = Otp()
        user = register(users, otp).user
        verify = uc.VerifyEmail(users, otp.service, FakeUnitOfWork())
        with pytest.raises(InvalidOtp):
            verify.execute("new@example.com", "999999")
        with pytest.raises(InvalidOtp):
            verify.execute("new@example.com", "12ab")  # format refusé sans consommer d'essai
        assert verify.execute("new@example.com", " 100 001 ").email_verified
        assert users.get(user.id).email_verified  # type: ignore[union-attr]
        with pytest.raises(InvalidOtp):  # usage unique ; et jamais de session pour un compte déjà vérifié
            verify.execute("new@example.com", "100001")

    def test_code_expires_and_attempts_are_limited(self, users: InMemoryUsers) -> None:
        otp = Otp()
        register(users, otp)
        verify = uc.VerifyEmail(users, otp.service, FakeUnitOfWork())
        otp.clock.advance(minutes=11)
        with pytest.raises(InvalidOtp):
            verify.execute("new@example.com", "100001")  # expiré
        resend = uc.RequestEmailVerification(users, otp.service, FakeUnitOfWork())
        resend.execute("new@example.com")
        assert otp.notifier.last_code() == "100002"
        for _ in range(5):
            with pytest.raises(InvalidOtp):
                verify.execute("new@example.com", "000000")
        with pytest.raises(InvalidOtp):
            verify.execute("new@example.com", "100002")  # 5 essais épuisés : il faut un nouveau code

    def test_wrong_codes_lock_the_account_for_an_hour(self, users: InMemoryUsers) -> None:
        otp = Otp()
        register(users, otp)
        verify = uc.VerifyEmail(users, otp.service, FakeUnitOfWork())
        resend = uc.RequestEmailVerification(users, otp.service, FakeUnitOfWork())
        for _ in range(2):
            for _ in range(5):
                with pytest.raises(InvalidOtp):
                    verify.execute("new@example.com", "000000")
            otp.clock.advance(seconds=61)
            resend.execute("new@example.com")
        with pytest.raises(RateLimited):
            verify.execute("new@example.com", otp.notifier.last_code())
        otp.clock.advance(minutes=61)  # verrou levé ; l'ancien code a expiré entre-temps : on en redemande un
        resend.execute("new@example.com")
        assert verify.execute("new@example.com", otp.notifier.last_code()).email_verified

    def test_resend_is_silent_and_throttled(self, users: InMemoryUsers) -> None:
        otp = Otp()
        register(users, otp)
        resend = uc.RequestEmailVerification(users, otp.service, FakeUnitOfWork())
        resend.execute("new@example.com")  # moins d'une minute après l'inscription : rien n'est renvoyé
        resend.execute("ghost@example.com")
        resend.execute("not an email")
        add(users, "verified@example.com")
        resend.execute("verified@example.com")
        assert len(otp.notifier.sent) == 1
        otp.clock.advance(seconds=61)
        resend.execute("new@example.com")
        assert [c for (_, _, c) in otp.notifier.sent] == ["100001", "100002"]

    def test_send_failure_keeps_the_account(self, users: InMemoryUsers) -> None:
        r = register(users, Otp(fail=True))
        assert not r.code_sent and users.email_exists(Email("new@example.com"))

    def test_existing_verified_address_is_not_revealed(self, users: InMemoryUsers) -> None:
        owner = add(users, "dup@example.com")
        otp = Otp()
        r = register(users, otp, "DUP@example.com")
        # Même réponse qu'une inscription normale, mais rien n'est créé ni modifié : le titulaire est prévenu.
        assert r.verification_required and r.code_sent and r.user.email.value == "dup@example.com"
        assert len(users.rows) == 1 and users.password_hash(owner.id) == f"h:{STRONG}"
        assert otp.notifier.sent == [("dup@example.com", "account_exists", "")]

    def test_unverified_account_can_be_taken_back_by_the_mailbox_owner(self, users: InMemoryUsers) -> None:
        otp = Otp()
        squat = register(users, otp, "victim@example.com").user  # quelqu'un « réserve » l'adresse
        otp.clock.advance(seconds=61)
        r = uc.RegisterUser(users, PlainHasher(), FakeUnitOfWork(), otp.service).execute(
            uc.RegisterCommand(email="victim@example.com", full_name="Vraie Personne", password=STRONG + "x"))
        assert r.user.id == squat.id and len(users.rows) == 1
        assert users.password_hash(squat.id) == f"h:{STRONG}x"  # l'ancien mot de passe ne sert plus
        verify = uc.VerifyEmail(users, otp.service, FakeUnitOfWork())
        assert verify.execute("victim@example.com", otp.notifier.last_code()).full_name == "Vraie Personne"

    def test_duplicate_still_rejected_without_email_verification(self, users: InMemoryUsers) -> None:
        add(users, "dup@example.com")
        with pytest.raises(EmailAlreadyUsed):
            uc.RegisterUser(users, PlainHasher(), FakeUnitOfWork(), Otp().service, verify_email=False).execute(
                uc.RegisterCommand(email="DUP@example.com", full_name="Jean Baptiste", password=STRONG))

    def test_rejects_weak_password(self, users: InMemoryUsers) -> None:
        with pytest.raises(WeakPassword) as err:
            uc.RegisterUser(users, PlainHasher(), FakeUnitOfWork(), Otp().service).execute(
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

    def test_other_ip_cannot_lock_the_account_quickly(self, users: InMemoryUsers) -> None:
        """Audit M1 : 3 échecs depuis la machine d'un tiers ne bloquent pas le titulaire du compte."""
        add(users, "ana@example.com")
        auth = self.make(users, InMemoryCounters(), FakeClock())
        for _ in range(3):
            with pytest.raises(InvalidCredentials):
                auth.execute(uc.LoginCommand("ana@example.com", "wrong", "6.6.6.6"))
        with pytest.raises(RateLimited):
            auth.execute(uc.LoginCommand("ana@example.com", STRONG, "6.6.6.6"))
        assert auth.execute(uc.LoginCommand("ana@example.com", STRONG, "1.1.1.1"))

    def test_account_wide_limit_still_applies(self, users: InMemoryUsers) -> None:
        add(users, "ana@example.com")
        policy = ThrottlePolicy(email_limit=3, account_limit=4)
        auth = uc.AuthenticateUser(users, InMemoryCounters(), PlainHasher(), FakeClock(), FakeUnitOfWork(), policy)
        for i in range(4):
            with pytest.raises(InvalidCredentials):
                auth.execute(uc.LoginCommand("ana@example.com", "wrong", f"10.0.0.{i}"))
        with pytest.raises(RateLimited):
            auth.execute(uc.LoginCommand("ana@example.com", STRONG, "1.1.1.1"))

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

    def test_reset_flow_with_code(self, users: InMemoryUsers) -> None:
        u, otp, rev = add(users, "a@example.com"), Otp(), RecordingRevoker()
        request = uc.RequestPasswordReset(users, otp.service, FakeUnitOfWork())
        request.execute("A@example.com")
        request.execute("ghost@example.com")
        request.execute("not an email")
        assert otp.notifier.sent == [("a@example.com", "password_reset", "100001")]
        reset = uc.ResetPassword(users, otp.service, PlainHasher(), rev, FakeUnitOfWork())
        with pytest.raises(InvalidOtp):
            reset.execute("a@example.com", "999999", "Brand-New-Pass-77")
        with pytest.raises(WeakPassword):  # mot de passe refusé : le code reste valable
            reset.execute("a@example.com", "100001", "court")
        with pytest.raises(InvalidOtp):
            reset.execute("ghost@example.com", "100001", "Brand-New-Pass-77")
        reset.execute("a@example.com", "100001", "Brand-New-Pass-77")
        assert users.password_hash(u.id) == "h:Brand-New-Pass-77" and rev.revoked == [u.id]
        with pytest.raises(InvalidOtp):
            reset.execute("a@example.com", "100001", "Other-New-Pass-88")  # usage unique

    def test_reset_code_also_verifies_the_address(self, users: InMemoryUsers) -> None:
        otp = Otp()
        user = register(users, otp).user
        uc.RequestPasswordReset(users, otp.service, FakeUnitOfWork()).execute("new@example.com")
        uc.ResetPassword(users, otp.service, PlainHasher(), RecordingRevoker(), FakeUnitOfWork()).execute(
            "new@example.com", otp.notifier.last_code(), "Kayak-Solide-4821")
        assert users.get(user.id).email_verified  # type: ignore[union-attr]


class TestAdminResetPassword:
    def test_temporary_password_follows_the_policy(self) -> None:
        from contexts.identity.domain.password_policy import password_problems

        pwds = {uc.temporary_password() for _ in range(50)}
        assert len(pwds) == 50 and all(not password_problems(p) and len(p) == 19 for p in pwds)

    def test_only_an_active_admin_resets_other_accounts(self, users: InMemoryUsers) -> None:
        admin, student = add(users, "root@example.com", Role.ADMIN), add(users, "s@example.com")
        mentor, rev = add(users, "m@example.com", Role.MENTOR), RecordingRevoker()
        reset = uc.AdminResetPassword(users, PlainHasher(), rev, FakeUnitOfWork())
        with pytest.raises(PermissionDenied):
            reset.execute(mentor.id, student.id)
        with pytest.raises(ValidationError):
            reset.execute(admin.id, admin.id)
        _, temp = reset.execute(admin.id, student.id)
        assert users.password_hash(student.id) == f"h:{temp}" and rev.revoked == [student.id]
        users.rows[student.id].status = UserStatus.DISABLED
        with pytest.raises(ValidationError):
            reset.execute(admin.id, student.id)
        with pytest.raises(NotFound):
            reset.execute(admin.id, uuid4())

    def test_admin_reset_unblocks_an_unverified_account(self, users: InMemoryUsers) -> None:
        admin = add(users, "root@example.com", Role.ADMIN)
        user = register(users, Otp()).user
        uc.AdminResetPassword(users, PlainHasher(), RecordingRevoker(), FakeUnitOfWork()).execute(admin.id, user.id)
        assert users.get(user.id).email_verified  # type: ignore[union-attr]


class TestSelfServiceSwitches:
    def test_registration_without_email_verification(self, users: InMemoryUsers) -> None:
        otp = Otp()
        r = uc.RegisterUser(users, PlainHasher(), FakeUnitOfWork(), otp.service, verify_email=False).execute(
            uc.RegisterCommand(email="n@example.com", full_name="Jean Baptiste", password=STRONG))
        assert not r.verification_required and r.user.email_verified and otp.notifier.sent == []

    def test_self_reset_can_be_disabled(self, users: InMemoryUsers) -> None:
        add(users, "a@example.com")
        otp = Otp()
        with pytest.raises(PermissionDenied):
            uc.RequestPasswordReset(users, otp.service, FakeUnitOfWork(), enabled=False).execute("a@example.com")
        with pytest.raises(PermissionDenied):
            uc.ResetPassword(users, otp.service, PlainHasher(), RecordingRevoker(), FakeUnitOfWork(),
                             enabled=False).execute("a@example.com", "123456", "Brand-New-Pass-77")
        assert otp.notifier.sent == []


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
