"""Ports transverses implémentés par l'infrastructure."""

from contextlib import AbstractContextManager
from datetime import datetime
from typing import Protocol


class UnitOfWork(Protocol):
    """Délimite une transaction : tout ou rien."""

    def __call__(self) -> AbstractContextManager[None]: ...


class Clock(Protocol):
    def now(self) -> datetime: ...
