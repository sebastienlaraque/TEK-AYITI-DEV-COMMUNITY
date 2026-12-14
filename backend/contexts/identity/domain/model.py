"""Modèle de domaine Identity (pur Python)."""

import re
from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum
from uuid import UUID

from shared.domain.errors import Conflict, PermissionDenied, ValidationError

from .otp import EmailNotVerified

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class Role(StrEnum):
    STUDENT = "student"
    MENTOR = "mentor"
    ADMIN = "admin"


class UserStatus(StrEnum):
    ACTIVE = "active"
    PENDING = "pending"
    DISABLED = "disabled"


@dataclass(frozen=True)
class Email:
    value: str

    def __post_init__(self) -> None:
        normalized = self.value.strip().lower()
        if len(normalized) > 254 or not _EMAIL_RE.match(normalized):
            raise ValidationError("Adresse e-mail invalide.", details={"email": ["invalid"]})
        object.__setattr__(self, "value", normalized)

    def __str__(self) -> str:
        return self.value


class InvalidCredentials(ValidationError):
    code = "invalid_credentials"
    default_message = "E-mail ou mot de passe incorrect."


class EmailAlreadyUsed(Conflict):
    code = "email_already_used"
    default_message = "Un compte existe déjà avec cette adresse e-mail."


class WeakPassword(ValidationError):
    code = "weak_password"
    default_message = "Le mot de passe ne respecte pas la politique de sécurité."


class AccountInactive(PermissionDenied):
    code = "account_inactive"
    default_message = "Ce compte n'est pas actif."


class SelfResetDisabled(PermissionDenied):
    code = "self_reset_disabled"
    default_message = "Pour réinitialiser votre mot de passe, contactez un administrateur de la plateforme."


class LastAdminRequired(Conflict):
    code = "last_admin"
    default_message = "Il doit rester au moins un administrateur actif."


@dataclass
class User:
    id: UUID
    email: Email
    full_name: str
    role: Role = Role.STUDENT
    status: UserStatus = UserStatus.ACTIVE
    bio: str = ""
    created_at: datetime | None = None
    preferred_language: str = "fr"
    group_name: str = ""
    avatar_version: int = 0
    email_verified: bool = True  # False tant que le code reçu à l'inscription n'a pas été saisi
    _events: list[str] = field(default_factory=list, repr=False, compare=False)

    def __post_init__(self) -> None:
        self.full_name = self.full_name.strip()
        if not 2 <= len(self.full_name) <= 120:
            raise ValidationError("Le nom doit contenir entre 2 et 120 caractères.", details={"full_name": ["length"]})

    @property
    def is_active(self) -> bool:
        return self.status is UserStatus.ACTIVE

    @property
    def is_admin(self) -> bool:
        return self.role is Role.ADMIN

    def ensure_can_log_in(self) -> None:
        if not self.email_verified:
            raise EmailNotVerified(details={"email": [self.email.value]})
        if not self.is_active:
            raise AccountInactive()

    def update_profile(self, *, full_name: str | None = None, bio: str | None = None,
                       preferred_language: str | None = None, group_name: str | None = None) -> None:
        if full_name is not None:
            name = full_name.strip()
            if not 2 <= len(name) <= 120:
                raise ValidationError("Le nom doit contenir entre 2 et 120 caractères.", details={"full_name": ["length"]})
            self.full_name = name
        if bio is not None:
            if len(bio) > 500:
                raise ValidationError("La bio est limitée à 500 caractères.", details={"bio": ["length"]})
            self.bio = bio
        if preferred_language is not None:
            if preferred_language not in SUPPORTED_LANGUAGES:
                raise ValidationError("Langue non prise en charge.", details={"preferred_language": ["invalid"]})
            self.preferred_language = preferred_language
        if group_name is not None:
            group = " ".join(group_name.split())
            if len(group) > 100:
                raise ValidationError("Le groupe est limité à 100 caractères.", details={"group_name": ["length"]})
            self.group_name = group

    def change_role(self, role: Role) -> bool:
        """Renvoie True si le rôle change (les sessions doivent alors être révoquées)."""
        if role is self.role:
            return False
        self.role = role
        return True

    def change_status(self, status: UserStatus) -> bool:
        if status is self.status:
            return False
        self.status = status
        return True


SUPPORTED_LANGUAGES = frozenset({"fr", "en", "ht"})
