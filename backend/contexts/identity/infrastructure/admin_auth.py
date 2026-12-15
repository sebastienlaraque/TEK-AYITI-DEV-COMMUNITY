"""Connexion à l'admin Django : mêmes règles que l'API (anti force brute, statut du compte), super admins seulement."""

from typing import Any

from django.contrib.auth.backends import ModelBackend
from django.core.exceptions import ValidationError as DjangoValidationError
from django.http import HttpRequest

from contexts.identity.domain.password_policy import password_problems
from shared.domain.errors import DomainError
from shared.infrastructure.client_ip import client_ip

from ..application.use_cases import LoginCommand
from . import container
from .models import User


class ThrottledSuperuserBackend(ModelBackend):
    def authenticate(self, request: HttpRequest | None, username: str | None = None, password: str | None = None,
                     **kwargs: Any) -> User | None:
        if not username or not password:
            return None
        ip = client_ip(request.META) if request else ""
        try:
            user = container.authenticate().execute(LoginCommand(email=username, password=password, ip=ip))
        except DomainError:
            return None
        row = User.objects.filter(pk=user.id).first()
        return row if row is not None and row.is_staff else None


class PasswordPolicyValidator:
    """Applique la politique de mot de passe du domaine aux formulaires Django (admin, createsuperuser)."""

    def validate(self, password: str, user: Any = None) -> None:
        problems = password_problems(password, full_name=getattr(user, "full_name", "") or "",
                                     email=getattr(user, "email", "") or "")
        if problems:
            raise DjangoValidationError(problems)

    def get_help_text(self) -> str:
        return "12 caractères minimum, avec des lettres et des chiffres."
