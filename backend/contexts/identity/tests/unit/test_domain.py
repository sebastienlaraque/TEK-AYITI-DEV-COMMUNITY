from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

from contexts.identity.domain.model import AccountInactive, Email, Role, User, UserStatus
from contexts.identity.domain.password_policy import password_problems
from contexts.identity.domain.throttle import FailureCounter, ThrottlePolicy
from shared.domain.errors import ValidationError


def make_user(**kw: object) -> User:
    return User(id=uuid4(), email=Email("ana@example.com"), full_name="Ana Pierre", **kw)  # type: ignore[arg-type]


class TestEmail:
    def test_normalizes_case_and_spaces(self) -> None:
        assert Email("  Ana@Example.COM ").value == "ana@example.com"

    @pytest.mark.parametrize("bad", ["", "ana", "ana@", "@x.com", "a b@x.com", "a@x"])
    def test_rejects_invalid(self, bad: str) -> None:
        with pytest.raises(ValidationError):
            Email(bad)


class TestUser:
    def test_defaults_to_active_student(self) -> None:
        u = make_user()
        assert u.role is Role.STUDENT and u.is_active and not u.is_admin

    def test_name_length_is_validated(self) -> None:
        with pytest.raises(ValidationError):
            User(id=uuid4(), email=Email("a@b.co"), full_name=" A ")

    def test_inactive_user_cannot_log_in(self) -> None:
        with pytest.raises(AccountInactive):
            make_user(status=UserStatus.DISABLED).ensure_can_log_in()

    def test_change_role_reports_change(self) -> None:
        u = make_user()
        assert u.change_role(Role.MENTOR) is True
        assert u.change_role(Role.MENTOR) is False

    def test_update_profile_validates(self) -> None:
        u = make_user()
        u.update_profile(full_name="  Ana Marie ", bio="Dev", preferred_language="ht")
        assert (u.full_name, u.bio, u.preferred_language) == ("Ana Marie", "Dev", "ht")
        with pytest.raises(ValidationError):
            u.update_profile(bio="x" * 501)
        with pytest.raises(ValidationError):
            u.update_profile(preferred_language="de")
        with pytest.raises(ValidationError):
            u.update_profile(full_name="A")


class TestPasswordPolicy:
    def test_strong_password_passes(self) -> None:
        assert password_problems("Kokoye-Lanmè-2026!", full_name="Ana Pierre", email="ana@example.com") == []

    @pytest.mark.parametrize("pwd,fragment", [
        ("Court1!", "12 caractères"),
        ("azertyuiop12", "courant"),
        ("aaaaaaaaaaaaaa", "courant"),
        ("abababababab", "répétitif"),
        ("Pierre-2026-xyz!", "proche"),
    ])
    def test_rejects_weak_passwords(self, pwd: str, fragment: str) -> None:
        problems = password_problems(pwd, full_name="Ana Pierre", email="ana@example.com")
        assert any(fragment in p for p in problems), problems

    def test_rejects_too_long(self) -> None:
        assert password_problems("Zx9!" * 60)


class TestThrottle:
    def test_locks_after_limit_and_resets_after_window(self) -> None:
        policy, now = ThrottlePolicy(email_limit=3), datetime(2026, 1, 1, tzinfo=UTC)
        c = FailureCounter(key="emailip:a@b.co|1.2.3.4", count=0, window_start=now)
        for _ in range(3):
            c.register_failure(now, policy)
        assert c.seconds_locked(now) > 0
        later = now + timedelta(minutes=31)
        assert c.seconds_locked(later) == 0
        c.register_failure(later, policy)
        assert c.count == 1

    def test_ip_limit_is_higher(self) -> None:
        assert ThrottlePolicy().limit_for("ip:1.2.3.4") == 30

    def test_account_wide_limit_is_much_higher(self) -> None:
        policy = ThrottlePolicy()
        assert policy.limit_for("email:a@b.co") == 50 and policy.limit_for("emailip:a@b.co|1.2.3.4") == 5
