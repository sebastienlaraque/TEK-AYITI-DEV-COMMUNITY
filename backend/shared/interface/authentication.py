"""JWT lu depuis un cookie HttpOnly, avec contrôle CSRF sur les méthodes non sûres."""

from datetime import timedelta
from typing import Any
from uuid import UUID

from django.http import HttpRequest, HttpResponse
from django.middleware.csrf import CsrfViewMiddleware
from django.utils import timezone
from rest_framework import exceptions
from rest_framework.request import Request
from rest_framework_simplejwt.authentication import JWTAuthentication

from shared.domain.errors import AuthenticationFailed

from .cookies import read_access_cookie
from .revocation import is_revoked


class _CSRFCheck(CsrfViewMiddleware):
    def _reject(self, request: HttpRequest, reason: str) -> Any:
        return reason


def _noop(_request: HttpRequest) -> HttpResponse:
    return HttpResponse()


def enforce_csrf(request: Request) -> None:
    check = _CSRFCheck(_noop)
    check.process_request(request)
    reason = check.process_view(request, None, (), {})  # type: ignore[arg-type]
    if reason:
        raise exceptions.PermissionDenied(f"Contrôle CSRF refusé : {reason}")


def _touch_activity(user: Any) -> None:
    """Dernière activité (« en ligne », suivi) : au plus une écriture par minute et par compte."""
    now = timezone.now()
    last = getattr(user, "last_activity_at", None)
    if last is None or now - last > timedelta(seconds=60):
        type(user).objects.filter(pk=user.pk).update(last_activity_at=now)
        user.last_activity_at = now


class CookieJWTAuthentication(JWTAuthentication):
    def authenticate(self, request: Request) -> tuple[Any, Any] | None:
        raw = read_access_cookie(request)
        if raw is None:
            return None
        validated = self.get_validated_token(raw.encode())
        user = self.get_user(validated)
        if not getattr(user, "is_active", False):
            raise exceptions.AuthenticationFailed("Compte inactif.", code="account_inactive")
        if int(validated.get("sv", 0)) != int(getattr(user, "session_version", 0)):
            # Session révoquée (mot de passe changé, rôle modifié…) : le jeton d'accès ne vaut plus rien.
            raise exceptions.AuthenticationFailed("Session expirée. Reconnectez-vous.", code="session_revoked")
        if is_revoked(validated):  # déconnexion : le jeton d'accès ne survit pas jusqu'à son expiration (P9)
            raise exceptions.AuthenticationFailed("Session fermée. Reconnectez-vous.", code="session_revoked")
        enforce_csrf(request)
        _touch_activity(user)
        return user, validated

    def authenticate_header(self, request: Request) -> str:
        return 'Cookie realm="api"'


def current_user_id(request: Request) -> UUID:
    pk = getattr(request.user, "pk", None)
    if not isinstance(pk, UUID):
        raise AuthenticationFailed()
    return pk
