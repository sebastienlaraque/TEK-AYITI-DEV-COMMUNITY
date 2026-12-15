import hashlib
import hmac
import logging
import secrets
from uuid import UUID

from django.conf import settings
from django.contrib.auth.hashers import check_password, make_password
from django.core.mail import send_mail
from django.db.models import F
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken

from ..domain.model import Email
from ..domain.otp import CODE_LENGTH, CODE_TTL, OtpPurpose
from .models import User

logger = logging.getLogger(__name__)

_DUMMY_HASH = make_password("mot-de-passe-factice-anti-timing")


class DjangoPasswordHasher:
    def hash(self, raw: str) -> str:
        return make_password(raw)

    def verify(self, raw: str, password_hash: str | None) -> bool:
        # Toujours un calcul Argon2, même sans compte : pas d'énumération par le temps de réponse.
        ok = check_password(raw, password_hash or _DUMMY_HASH)
        return ok and password_hash is not None


class JwtSessionRevoker:
    """Met en liste noire tous les refresh tokens du compte et invalide aussitôt ses access tokens
    (nouvelle version de session, vérifiée par CookieJWTAuthentication)."""

    def revoke_all(self, user_id: UUID) -> None:
        User.objects.filter(pk=user_id).update(session_version=F("session_version") + 1)
        for token in OutstandingToken.objects.filter(user_id=user_id).exclude(blacklistedtoken__isnull=False):
            BlacklistedToken.objects.get_or_create(token=token)


class HmacOtpCodes:
    """Code à 6 chiffres tiré au hasard (secrets) ; empreinte HMAC-SHA256 liée à la clé secrète du serveur."""

    def generate(self) -> str:
        return f"{secrets.randbelow(10**CODE_LENGTH):0{CODE_LENGTH}d}"

    def digest(self, code: str) -> str:
        return hmac.new(settings.SECRET_KEY.encode(), f"otp:{code}".encode(), hashlib.sha256).hexdigest()

    def matches(self, code: str, code_hash: str) -> bool:
        return hmac.compare_digest(self.digest(code), code_hash)


_SUBJECTS = {
    OtpPurpose.VERIFY_EMAIL: "Votre code de vérification",
    OtpPurpose.PASSWORD_RESET: "Votre code de réinitialisation du mot de passe",
}
_INTROS = {
    OtpPurpose.VERIFY_EMAIL: "Voici votre code pour confirmer votre adresse e-mail et activer votre compte :",
    OtpPurpose.PASSWORD_RESET: "Voici votre code pour choisir un nouveau mot de passe :",
}


class EmailNotifier:
    def send_otp(self, email: Email, full_name: str, purpose: OtpPurpose, code: str) -> bool:
        minutes = int(CODE_TTL.total_seconds() // 60)
        try:
            send_mail(
                subject=f"TEK-AYITI DevCommunity — {_SUBJECTS[purpose]} : {code}",
                message=(f"Bonjour {full_name},\n\n{_INTROS[purpose]}\n\n    {code}\n\n"
                         f"Ce code expire dans {minutes} minutes et ne peut servir qu'une fois.\n"
                         "Ne le communiquez à personne : l'équipe TEK-AYITI ne vous le demandera jamais.\n\n"
                         "Si vous n'êtes pas à l'origine de cette demande, ignorez ce message."),
                from_email=None, recipient_list=[email.value],
            )
        except Exception:  # SMTP injoignable, identifiants refusés… : l'utilisateur pourra redemander un code
            logger.exception("Envoi du code OTP impossible (%s)", purpose.value)
            return False
        return True

    def send_account_exists(self, email: Email, full_name: str) -> bool:
        try:
            send_mail(
                subject="TEK-AYITI DevCommunity — Votre adresse a servi à une nouvelle inscription",
                message=(f"Bonjour {full_name},\n\nQuelqu'un vient d'essayer de créer un compte avec votre adresse "
                         "e-mail. Votre compte existe déjà : aucun nouveau compte n'a été créé.\n\n"
                         "Si c'était vous, connectez-vous, ou utilisez « Mot de passe oublié » si vous ne vous "
                         "en souvenez plus.\n\nSinon, ignorez ce message : votre compte n'a pas été modifié."),
                from_email=None, recipient_list=[email.value],
            )
        except Exception:
            logger.exception("Envoi de l'avis d'inscription en double impossible")
            return False
        return True
