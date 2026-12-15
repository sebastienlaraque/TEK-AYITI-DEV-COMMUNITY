"""Crée le premier super administrateur au déploiement s'il n'en existe aucun (idempotent).

Lit SUPERADMIN_EMAIL, SUPERADMIN_PASSWORD et SUPERADMIN_NAME dans l'environnement. N'affiche jamais le mot de passe.

Récupération d'accès : avec SUPERADMIN_RESET_PASSWORD=1, le compte SUPERADMIN_EMAIL reçoit SUPERADMIN_PASSWORD
(et ses blocages de connexion sont levés), même si un super administrateur existe déjà. Sans effet si le mot de passe
est déjà celui-là : la variable peut rester en place, mais mieux vaut la retirer une fois l'accès retrouvé.
"""

import os
from typing import Any

from django.core.management.base import BaseCommand

from contexts.identity.domain.password_policy import password_problems
from contexts.identity.infrastructure.models import LoginFailure, User


class Command(BaseCommand):
    help = "Crée le super administrateur défini par SUPERADMIN_EMAIL / SUPERADMIN_PASSWORD s'il n'en existe aucun."

    def handle(self, *args: Any, **options: Any) -> None:
        if os.getenv("SUPERADMIN_RESET_PASSWORD", "").strip() == "1":
            self.reset_password()
            return
        if User.objects.filter(is_superuser=True, role="admin").exists():
            self.stdout.write("Super administrateur déjà présent : rien à faire.")
            return
        email = os.getenv("SUPERADMIN_EMAIL", "").strip().lower()
        password = os.getenv("SUPERADMIN_PASSWORD", "")
        name = os.getenv("SUPERADMIN_NAME", "").strip() or "Super Administrateur"
        if not email or not password:
            self.stdout.write(self.style.WARNING("SUPERADMIN_EMAIL / SUPERADMIN_PASSWORD absents : aucun compte créé."))
            return
        problems = password_problems(password, full_name=name, email=email)
        if problems:  # jamais bloquant : le site doit démarrer même si la variable est mal choisie
            self.stderr.write(self.style.ERROR("SUPERADMIN_PASSWORD refusé (aucun compte créé) : " + " ".join(problems)))
            return
        user = User.objects.filter(email__iexact=email).first()
        if user is None:
            User.objects.create_superuser(email, password, full_name=name)
        else:  # le compte existe déjà : on le promeut, sans toucher à son mot de passe
            user.role, user.status, user.is_superuser = "admin", "active", True
            user.save(update_fields=["role", "status", "is_superuser", "updated_at"])
        # Les journaux de déploiement sont lus par d'autres : l'adresse y est masquée.
        self.stdout.write(self.style.SUCCESS(f"Super administrateur prêt : {mask_email(email)}"))


    def reset_password(self) -> None:
        email = os.getenv("SUPERADMIN_EMAIL", "").strip().lower()
        password = os.getenv("SUPERADMIN_PASSWORD", "")
        user = User.objects.filter(email__iexact=email).first() if email else None
        if user is None or not password:
            self.stderr.write(self.style.ERROR(
                "SUPERADMIN_RESET_PASSWORD : compte SUPERADMIN_EMAIL introuvable ou SUPERADMIN_PASSWORD vide."))
            return
        problems = password_problems(password, full_name=user.full_name, email=email)
        if problems:
            self.stderr.write(self.style.ERROR("SUPERADMIN_PASSWORD refusé (rien changé) : " + " ".join(problems)))
            return
        if user.check_password(password) and user.is_active and user.is_superuser and user.role == "admin":
            self.stdout.write("Mot de passe du super administrateur déjà à jour : rien à faire.")
            return
        user.set_password(password)
        user.role, user.status, user.is_superuser = "admin", "active", True
        user.save(update_fields=["password", "role", "status", "is_superuser", "updated_at"])
        LoginFailure.objects.filter(key__icontains=email).delete()
        self.stdout.write(self.style.SUCCESS(
            f"Mot de passe réinitialisé : {mask_email(email)}. Retirez SUPERADMIN_RESET_PASSWORD de Render."))


def mask_email(email: str) -> str:
    """« admin@exemple.org » → « a***@e***.org »."""
    local, _, domain = email.partition("@")
    host, dot, tld = domain.rpartition(".")
    return f"{local[:1]}***@{host[:1]}***{dot}{tld}" if host else f"{local[:1]}***@***"
