"""Authentification des WebSockets par le même cookie JWT HttpOnly que l'API.

Le contrôle CSRF n'existe pas pour un WebSocket : la protection contre le détournement de connexion
(CSWSH) vient de la vérification de l'en-tête Origin (AllowedHostsOriginValidator, config/asgi.py).
"""

from __future__ import annotations

from http.cookies import SimpleCookie
from typing import Any

from channels.db import database_sync_to_async
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.exceptions import AuthenticationFailed, InvalidToken, TokenError

from .cookies import auth_cookie_config
from .revocation import is_revoked


def _cookie(scope: dict[str, Any], name: str) -> str | None:
    for key, value in scope.get("headers", []):
        if key == b"cookie":
            jar: SimpleCookie = SimpleCookie()
            try:
                jar.load(value.decode("latin-1"))
            except Exception:  # noqa: BLE001 — cookie mal formé : pas d'utilisateur
                return None
            morsel = jar.get(name)
            return morsel.value if morsel else None
    return None


def session_from_access_token(raw: str | None) -> tuple[Any, int, str] | None:
    """(utilisateur actif dont la session n'a pas été révoquée, expiration du jeton en secondes Unix, jti),
    sinon None."""
    if not raw:
        return None
    auth = JWTAuthentication()
    try:
        token = auth.get_validated_token(raw.encode())
        user = auth.get_user(token)
    except (InvalidToken, TokenError, AuthenticationFailed):
        return None
    if not getattr(user, "is_active", False):
        return None
    if int(token.get("sv", 0)) != int(getattr(user, "session_version", 0)) or is_revoked(token):
        return None
    return user, int(token["exp"]), str(token.get("jti", ""))


def user_from_access_token(raw: str | None) -> Any | None:
    """Utilisateur actif dont la session n'a pas été révoquée, sinon None."""
    session = session_from_access_token(raw)
    return session[0] if session else None


def session_still_valid(user_id: Any, session_version: int, jti: str = "") -> bool:
    """Le compte est toujours actif et sa session n'a pas été révoquée (déconnexion, rôle, désactivation)."""
    from django.contrib.auth import get_user_model

    if jti and is_revoked({"jti": jti}):
        return False

    user = get_user_model().objects.filter(pk=user_id).first()
    return bool(user and user.is_active and int(user.session_version) == int(session_version))


class CookieJWTWebSocketMiddleware:
    """Pose scope["user"] (ou None) et scope["token_exp"] à partir du cookie d'accès."""

    def __init__(self, app: Any) -> None:
        self.app = app

    async def __call__(self, scope: dict[str, Any], receive: Any, send: Any) -> Any:
        raw = _cookie(scope, auth_cookie_config().access)
        session = await database_sync_to_async(session_from_access_token)(raw)
        user, exp, jti = session if session else (None, 0, "")
        scope = {**scope, "user": user, "token_exp": exp, "token_jti": jti}
        return await self.app(scope, receive, send)
