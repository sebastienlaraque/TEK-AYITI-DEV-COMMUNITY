"""Protection contre la surcharge : pool de connexions, Argon2 borné, 503 quand la base sature."""

import threading
import time
from pathlib import Path

import pytest
from django.contrib.auth.hashers import Argon2PasswordHasher, make_password
from django.db import OperationalError
from django.test import override_settings

from config.settings.base import enable_db_pool
from contexts.identity.infrastructure import hashers
from contexts.identity.infrastructure.adapters import DjangoPasswordHasher
from contexts.identity.infrastructure.models import User
from contexts.identity.tests.factories import PASSWORD, UserFactory
from shared.interface.exceptions import api_exception_handler

BOUNDED = ["contexts.identity.infrastructure.hashers.BoundedArgon2PasswordHasher"]


def test_pool_caps_connections_and_disables_persistent_ones() -> None:
    db: dict = {"CONN_MAX_AGE": 60}
    enable_db_pool(db, max_size=8, timeout=10)
    pool = db["OPTIONS"]["pool"]
    assert db["CONN_MAX_AGE"] == 0
    assert (pool["min_size"], pool["max_size"], pool["timeout"]) == (1, 8, 10)
    assert db["CONN_HEALTH_CHECKS"] is True


def test_pool_size_zero_keeps_classic_connections() -> None:
    db: dict = {"CONN_MAX_AGE": 60}
    enable_db_pool(db, max_size=0, timeout=10)
    assert db == {"CONN_MAX_AGE": 60}


def test_render_settings_enable_the_pool() -> None:
    src = Path("config/settings/render.py").read_text(encoding="utf-8")
    assert 'enable_db_pool(DATABASES["default"], env.int("DB_POOL_MAX_SIZE", default=8)' in src


@override_settings(PASSWORD_HASHERS=BOUNDED)
def test_bounded_argon2_uses_19_mib_and_one_lane() -> None:
    encoded = make_password(PASSWORD)
    assert encoded.startswith("argon2$argon2id$") and "m=19456,t=2,p=1" in encoded


def test_bounded_argon2_runs_at_most_two_hashes_at_once(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    running, peak, lock = 0, 0, threading.Lock()

    def slow_encode(self, password, salt):  # type: ignore[no-untyped-def]
        nonlocal running, peak
        with lock:
            running += 1
            peak = max(peak, running)
        time.sleep(0.05)
        with lock:
            running -= 1
        return "x"

    monkeypatch.setattr(Argon2PasswordHasher, "encode", slow_encode)
    hasher = hashers.BoundedArgon2PasswordHasher()
    threads = [threading.Thread(target=hasher.encode, args=("p", "saltsaltsalt")) for _ in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert peak == 2


@pytest.mark.django_db
@override_settings(PASSWORD_HASHERS=BOUNDED)
def test_old_heavy_hash_is_rewritten_at_next_login() -> None:
    old = Argon2PasswordHasher().encode(PASSWORD, "saltsaltsaltsalt")  # réglages Django : 100 Mo, p=8
    user = UserFactory(email="old@example.com", password=old)
    assert DjangoPasswordHasher().verify(PASSWORD, old)
    user.refresh_from_db()
    assert "m=19456,t=2,p=1" in user.password and user.password != old


@pytest.mark.django_db
@override_settings(PASSWORD_HASHERS=BOUNDED)
def test_wrong_password_does_not_rewrite_the_hash() -> None:
    old = Argon2PasswordHasher().encode(PASSWORD, "saltsaltsaltsalt")
    UserFactory(email="old2@example.com", password=old)
    assert not DjangoPasswordHasher().verify("mauvais", old)
    assert User.objects.get(email="old2@example.com").password == old


def test_database_overload_answers_503_with_retry_after() -> None:
    response = api_exception_handler(OperationalError("pool timeout"), {})
    assert response is not None and response.status_code == 503
    assert response["Retry-After"] == "5"
    assert response.data["error"]["code"] == "service_unavailable"
