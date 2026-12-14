"""Codes à usage unique (OTP) envoyés par e-mail : vérification d'adresse et mot de passe oublié."""

from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import StrEnum
from uuid import UUID

from shared.domain.errors import PermissionDenied, ValidationError

CODE_LENGTH = 6
CODE_TTL = timedelta(minutes=10)
MAX_ATTEMPTS = 5
RESEND_COOLDOWN = timedelta(seconds=60)


class OtpPurpose(StrEnum):
    VERIFY_EMAIL = "verify_email"
    PASSWORD_RESET = "password_reset"  # noqa: S105 (nom d'usage, pas un mot de passe)


class InvalidOtp(ValidationError):
    code = "invalid_otp"
    default_message = "Code invalide ou expiré. Vérifiez le code reçu ou demandez-en un nouveau."


class EmailNotVerified(PermissionDenied):
    code = "email_not_verified"
    default_message = "Adresse e-mail non vérifiée : saisissez le code reçu par e-mail."


@dataclass
class OtpChallenge:
    """Un seul code actif par compte et par usage ; seul son empreinte est stockée."""

    user_id: UUID
    purpose: OtpPurpose
    code_hash: str
    created_at: datetime
    expires_at: datetime
    attempts: int = 0

    @classmethod
    def issue(cls, user_id: UUID, purpose: OtpPurpose, code_hash: str, now: datetime) -> "OtpChallenge":
        return cls(user_id=user_id, purpose=purpose, code_hash=code_hash, created_at=now, expires_at=now + CODE_TTL)

    def is_usable(self, now: datetime) -> bool:
        return now < self.expires_at and self.attempts < MAX_ATTEMPTS

    def in_cooldown(self, now: datetime) -> bool:
        return now < self.created_at + RESEND_COOLDOWN


def normalize_code(raw: str) -> str:
    """Accepte « 123 456 » ou « 123-456 » ; tout autre format est rejeté."""
    code = "".join(ch for ch in raw if ch not in " -")
    if len(code) != CODE_LENGTH or not code.isdigit():
        raise InvalidOtp(details={"code": ["format"]})
    return code
