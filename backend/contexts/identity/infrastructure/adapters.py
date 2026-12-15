import logging
from uuid import UUID

from django.contrib.auth.hashers import check_password, make_password
from django.db.models import F
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken

from .models import User

logger = logging.getLogger(__name__)

_DUMMY_HASH = make_password("mot-de-passe-factice-anti-timing")


class DjangoPasswordHasher:
    def hash(self, raw: str) -> str:
        return make_password(raw)

    def verify(self, raw: str, password_hash: str | None) -> bool:
        # Toujours un calcul Argon2, même sans compte : pas d'énumération par le temps de réponse.
        ok = check_password(raw, password_hash or _DUMMY_HASH, setter=self._rehasher(password_hash))
        return ok and password_hash is not None

    @staticmethod
    def _rehasher(password_hash: str | None):  # type: ignore[no-untyped-def]
        """Réécrit un ancien hachage (paramètres Argon2 plus lourds) après une connexion réussie."""

        def _set(raw: str) -> None:
            if password_hash:
                User.objects.filter(password=password_hash).update(password=make_password(raw))

        return _set


class JwtSessionRevoker:
    """Met en liste noire tous les refresh tokens du compte et invalide aussitôt ses access tokens
    (nouvelle version de session, vérifiée par CookieJWTAuthentication)."""

    def revoke_all(self, user_id: UUID) -> None:
        User.objects.filter(pk=user_id).update(session_version=F("session_version") + 1)
        for token in OutstandingToken.objects.filter(user_id=user_id).exclude(blacklistedtoken__isnull=False):
            BlacklistedToken.objects.get_or_create(token=token)
