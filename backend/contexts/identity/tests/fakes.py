from dataclasses import replace
from uuid import UUID

from contexts.identity.domain.model import Email, Role, User, UserStatus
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


class FakeResetTokens:
    def make(self, user_id: UUID) -> str:
        return f"tok-{user_id}"

    def check(self, user_id: UUID, token: str) -> bool:
        return token == f"tok-{user_id}"


class RecordingNotifier:
    def __init__(self) -> None:
        self.sent: list[tuple[str, str]] = []

    def send_password_reset(self, email: Email, full_name: str, user_id: UUID, token: str) -> None:
        self.sent.append((email.value, token))
