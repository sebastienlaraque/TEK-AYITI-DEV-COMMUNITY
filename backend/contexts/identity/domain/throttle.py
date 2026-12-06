"""Anti force brute : règles pures sur un compteur d'échecs."""

from dataclasses import dataclass
from datetime import datetime, timedelta


@dataclass(frozen=True)
class ThrottlePolicy:
    email_limit: int = 5
    ip_limit: int = 30
    window: timedelta = timedelta(minutes=15)
    lock: timedelta = timedelta(minutes=15)

    def limit_for(self, key: str) -> int:
        return self.ip_limit if key.startswith("ip:") else self.email_limit


@dataclass
class FailureCounter:
    key: str
    count: int
    window_start: datetime
    locked_until: datetime | None = None

    def register_failure(self, now: datetime, policy: ThrottlePolicy) -> None:
        if now - self.window_start > policy.window:
            self.count, self.window_start, self.locked_until = 0, now, None
        self.count += 1
        if self.count >= policy.limit_for(self.key):
            self.locked_until = now + policy.lock

    def seconds_locked(self, now: datetime) -> int:
        if self.locked_until and self.locked_until > now:
            return int((self.locked_until - now).total_seconds()) + 1
        return 0
