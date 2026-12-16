"""Jetons d'accès révoqués à la déconnexion (audit P9).

Un jeton d'accès JWT reste valable jusqu'à son expiration (15 min) : la déconnexion met donc son identifiant
(jti) dans le cache partagé (en base sur Render) jusqu'à cette expiration, et l'authentification le refuse.
"""

import time
from typing import Any

from django.core.cache import cache
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import AccessToken

_PREFIX = "revoked-access:"


def revoke_access_token(raw: str | None) -> None:
    if not raw:
        return
    try:
        token = AccessToken(raw)  # type: ignore[arg-type]  # accepte une chaîne (jeton encodé)
    except TokenError:
        return  # jeton déjà invalide ou expiré : rien à révoquer
    ttl = int(token["exp"]) - int(time.time())
    if ttl > 0:
        cache.set(_PREFIX + str(token["jti"]), 1, timeout=ttl + 5)


def is_revoked(token: Any) -> bool:
    jti = token.get("jti") if hasattr(token, "get") else None
    return bool(jti) and cache.get(_PREFIX + str(jti)) is not None
