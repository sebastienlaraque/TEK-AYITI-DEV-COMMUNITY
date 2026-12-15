"""Audit R3 / R5 : limites de débit sur l'inscription, les envois de code et les soumissions."""

import pytest
from django.core.cache import cache
from django.test import override_settings

pytestmark = [pytest.mark.django_db]

RATES = {"api": "100000/hour", "signup": "3/hour", "email_code": "2/hour", "submit": "100000/hour"}


@override_settings(THROTTLE_RATES=RATES)
def test_signup_is_limited_per_ip(make_client) -> None:  # type: ignore[no-untyped-def]
    cache.clear()
    client = make_client()
    codes = [client.post("/api/v1/auth/register/", {"email": f"u{i}@example.com", "full_name": "Jean Baptiste",
                                                     "password": "Kokoye-Lanmè-2026!"}, format="json").status_code
             for i in range(4)]
    assert codes[:3] == [201, 201, 201] and codes[3] == 429
    cache.clear()


@override_settings(THROTTLE_RATES=RATES, TRUSTED_PROXY_HOPS=2)
def test_signup_limit_follows_the_real_client_ip(make_client) -> None:  # type: ignore[no-untyped-def]
    """Derrière Render, deux visiteurs différents ne partagent pas le compteur du proxy."""
    cache.clear()
    client = make_client()

    def register(i: int, ip: str) -> int:
        return int(client.post("/api/v1/auth/register/", {"email": f"v{i}@example.com", "full_name": "Jean Baptiste",
                                                          "password": "Kokoye-Lanmè-2026!"}, format="json",
                               HTTP_X_FORWARDED_FOR=f"{ip}, 104.22.17.40").status_code)
    assert [register(i, "1.1.1.1") for i in range(4)][-1] == 429
    assert register(9, "2.2.2.2") == 201
    cache.clear()


@override_settings(THROTTLE_RATES=RATES)
def test_code_emails_are_limited_per_ip(make_client) -> None:  # type: ignore[no-untyped-def]
    cache.clear()
    client = make_client()
    codes = [client.post("/api/v1/auth/password-reset/", {"email": f"x{i}@example.com"}, format="json").status_code
             for i in range(3)]
    assert codes == [202, 202, 429]
    cache.clear()
