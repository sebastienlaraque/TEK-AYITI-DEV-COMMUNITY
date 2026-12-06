from uuid import UUID

from django.conf import settings
from django.contrib.auth.hashers import check_password, make_password
from django.contrib.auth.tokens import PasswordResetTokenGenerator
from django.core.mail import send_mail
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken

from ..domain.model import Email
from . import models as m

_DUMMY_HASH = make_password("mot-de-passe-factice-anti-timing")


class DjangoPasswordHasher:
    def hash(self, raw: str) -> str:
        return make_password(raw)

    def verify(self, raw: str, password_hash: str | None) -> bool:
        # Toujours un calcul Argon2, même sans compte : pas d'énumération par le temps de réponse.
        ok = check_password(raw, password_hash or _DUMMY_HASH)
        return ok and password_hash is not None


class JwtSessionRevoker:
    """Met en liste noire tous les refresh tokens du compte ; les access tokens expirent en 15 min max."""

    def revoke_all(self, user_id: UUID) -> None:
        for token in OutstandingToken.objects.filter(user_id=user_id).exclude(blacklistedtoken__isnull=False):
            BlacklistedToken.objects.get_or_create(token=token)


class DjangoPasswordResetTokens:
    """Jeton signé, invalidé dès que le mot de passe change (générateur Django)."""

    _generator = PasswordResetTokenGenerator()

    def make(self, user_id: UUID) -> str:
        return self._generator.make_token(m.User.objects.get(pk=user_id))

    def check(self, user_id: UUID, token: str) -> bool:
        user = m.User.objects.filter(pk=user_id).first()
        return bool(user and self._generator.check_token(user, token))


class EmailNotifier:
    def send_password_reset(self, email: Email, full_name: str, user_id: UUID, token: str) -> None:
        link = f"{settings.PASSWORD_RESET_URL}?uid={user_id}&token={token}"
        send_mail(
            subject="TEK-AYITI DevCommunity — réinitialisation du mot de passe",
            message=(f"Bonjour {full_name},\n\nPour choisir un nouveau mot de passe, ouvrez ce lien :\n{link}\n\n"
                     "Si vous n'êtes pas à l'origine de cette demande, ignorez ce message."),
            from_email=None, recipient_list=[email.value],
        )
