from dataclasses import replace
from uuid import UUID

from contexts.identity.domain.model import Email, Role, User, UserStatus
from contexts.identity.domain.otp import OtpChallenge, OtpPurpose
from contexts.identity.domain.throttle import FailureCounter


class InMemoryUsers:
    def __init__(self) -> None:
        self.rows: dict[UUID, User] = {}
        self.hashes: dict[UUID, str] = {}

    def get(self, user_id: UUID) -> User | None:
        u = self.rows.get(user_id)
        return replace(u) if u else None

    def get_by_email(self, email: Email) -> User | None:
        return next((replace(u) for u in self.rows.values() if u.email == email), None)

    def email_exists(self, email: Email) -> bool:
        return any(u.email == email for u in self.rows.values())

    def add(self, user: User, password_hash: str) -> None:
        self.rows[user.id], self.hashes[user.id] = replace(user), password_hash

    def save(self, user: User) -> None:
        self.rows[user.id] = replace(user)

    def lock_for_update(self, user_id: UUID) -> User | None:
        return self.get(user_id)

    def password_hash(self, user_id: UUID) -> str | None:
        return self.hashes.get(user_id)

    def set_password_hash(self, user_id: UUID, password_hash: str) -> None:
        self.hashes[user_id] = password_hash

    def count_active_with_role(self, role: Role) -> int:
        return sum(1 for u in self.rows.values() if u.role is role and u.status is UserStatus.ACTIVE)

    def list(self, *, role: Role | None, search: str | None, offset: int, limit: int) -> tuple[list[User], int]:
        items = [u for u in self.rows.values() if (role is None or u.role is role)
                 and (not search or search.lower() in u.full_name.lower())]
        return items[offset:offset + limit], len(items)


class InMemoryCounters:
    def __init__(self) -> None:
        self.rows: dict[str, FailureCounter] = {}

    def get(self, key: str) -> FailureCounter | None:
        c = self.rows.get(key)
        return replace(c) if c else None

    def save(self, counter: FailureCounter) -> None:
        self.rows[counter.key] = replace(counter)

    def delete(self, keys: list[str]) -> None:
        for k in keys:
            self.rows.pop(k, None)


class PlainHasher:
    def hash(self, raw: str) -> str:
        return f"h:{raw}"

    def verify(self, raw: str, password_hash: str | None) -> bool:
        return password_hash == f"h:{raw}"


class RecordingRevoker:
    def __init__(self) -> None:
        self.revoked: list[UUID] = []

    def revoke_all(self, user_id: UUID) -> None:
        self.revoked.append(user_id)


class InMemoryOtps:
    def __init__(self) -> None:
        self.rows: dict[tuple[UUID, OtpPurpose], OtpChallenge] = {}

    def get(self, user_id: UUID, purpose: OtpPurpose) -> OtpChallenge | None:
        c = self.rows.get((user_id, purpose))
        return replace(c) if c else None

    def replace(self, challenge: OtpChallenge) -> None:
        self.rows[(challenge.user_id, challenge.purpose)] = replace(challenge)

    def save_attempts(self, challenge: OtpChallenge) -> None:
        self.rows[(challenge.user_id, challenge.purpose)].attempts = challenge.attempts

    def delete(self, user_id: UUID, purpose: OtpPurpose) -> None:
        self.rows.pop((user_id, purpose), None)


class SequentialCodes:
    """Codes prévisibles : 100001, 100002… ; empreinte lisible pour les tests."""

    def __init__(self) -> None:
        self.n = 100_000

    def generate(self) -> str:
        self.n += 1
        return str(self.n)

    def digest(self, code: str) -> str:
        return f"d:{code}"

    def matches(self, code: str, code_hash: str) -> bool:
        return code_hash == f"d:{code}"


class RecordingNotifier:
    def __init__(self, *, fail: bool = False) -> None:
        self.sent: list[tuple[str, str, str]] = []
        self.fail = fail

    def send_otp(self, email: Email, full_name: str, purpose: OtpPurpose, code: str) -> bool:
        if self.fail:
            return False
        self.sent.append((email.value, purpose.value, code))
        return True

    def send_account_exists(self, email: Email, full_name: str) -> bool:
        if self.fail:
            return False
        self.sent.append((email.value, "account_exists", ""))
        return True

    def last_code(self) -> str:
        return self.sent[-1][2]
