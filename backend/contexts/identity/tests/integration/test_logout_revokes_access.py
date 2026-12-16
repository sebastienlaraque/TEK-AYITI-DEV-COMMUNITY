"""Audit P9 : après la déconnexion, le jeton d'accès copié avant ne donne plus accès à l'API."""

import pytest
from django.core.cache import cache

pytestmark = pytest.mark.django_db


def test_access_token_is_dead_after_logout(login_as, make_client) -> None:  # type: ignore[no-untyped-def]
    cache.clear()
    client, _ = login_as("student")
    stolen = client.cookies["tek_access"].value
    assert client.get("/api/v1/me/").status_code == 200
    assert client.post("/api/v1/auth/logout/").status_code == 204
    other = make_client()
    other.cookies["tek_access"] = stolen
    assert other.get("/api/v1/me/").status_code == 401
    cache.clear()


def test_other_sessions_survive_a_logout(login_as, make_client) -> None:  # type: ignore[no-untyped-def]
    """Seule la session déconnectée est coupée : un autre appareil du même compte reste connecté."""
    from contexts.identity.tests.factories import PASSWORD

    cache.clear()
    first, user = login_as("student")
    second = make_client()
    assert second.post("/api/v1/auth/login/", {"email": user.email, "password": PASSWORD}, format="json").status_code == 200
    assert first.post("/api/v1/auth/logout/").status_code == 204
    assert second.get("/api/v1/me/").status_code == 200
    cache.clear()
