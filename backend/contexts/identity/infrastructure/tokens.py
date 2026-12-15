import contextlib
from typing import Any, cast
from uuid import UUID

from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.serializers import TokenRefreshSerializer
from rest_framework_simplejwt.tokens import RefreshToken

from shared.domain.errors import AuthenticationFailed

from . import models as m


def issue_tokens(user_id: UUID) -> tuple[str, str]:
    refresh = RefreshToken.for_user(m.User.objects.get(pk=user_id))
    role, version = m.User.objects.values_list("role", "session_version").get(pk=user_id)
    refresh["role"] = role
    refresh["sv"] = version  # recopié dans l'access token (et à chaque rafraîchissement)
    return str(refresh.access_token), str(refresh)


def rotate(raw_refresh: str | None) -> tuple[str, str]:
    if not raw_refresh:
        raise AuthenticationFailed("Session expirée. Reconnectez-vous.")
    serializer = TokenRefreshSerializer(data={"refresh": raw_refresh})
    try:
        serializer.is_valid(raise_exception=True)
    except Exception as exc:
        raise AuthenticationFailed("Session expirée. Reconnectez-vous.") from exc
    access = serializer.validated_data["access"]
    user_id = RefreshToken(cast(Any, serializer.validated_data.get("refresh", raw_refresh)), verify=False)["user_id"]
    if not m.User.objects.filter(pk=user_id, status="active").exists():
        raise AuthenticationFailed("Compte inactif.")
    return access, serializer.validated_data.get("refresh", raw_refresh)


def blacklist(raw_refresh: str | None) -> None:
    if not raw_refresh:
        return
    with contextlib.suppress(TokenError):  # jeton déjà invalide : rien à révoquer
        RefreshToken(cast(Any, raw_refresh)).blacklist()
