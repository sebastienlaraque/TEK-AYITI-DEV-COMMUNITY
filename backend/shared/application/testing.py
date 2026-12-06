"""Doubles de test des ports transverses (utilisés par les tests unitaires de use cases)."""

from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta


class FakeUnitOfWork:
    def __init__(self) -> None:
        self.commits = 0

    @contextmanager
    def __call__(self) -> Iterator[None]:
        yield
        self.commits += 1


class FakeClock:
    def __init__(self, start: datetime | None = None) -> None:
        self.current = start or datetime(2026, 1, 1, tzinfo=UTC)

    def now(self) -> datetime:
        return self.current

    def advance(self, **kwargs: float) -> None:
        self.current += timedelta(**kwargs)
