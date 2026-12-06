from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime

from django.db import transaction
from django.utils import timezone


class DjangoUnitOfWork:
    @contextmanager
    def __call__(self) -> Iterator[None]:
        with transaction.atomic():
            yield


class SystemClock:
    def now(self) -> datetime:
        return timezone.now()
