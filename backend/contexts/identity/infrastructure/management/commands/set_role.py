from typing import Any

from django.core.management.base import BaseCommand, CommandError, CommandParser

from contexts.identity.domain.model import Role
from contexts.identity.infrastructure.adapters import JwtSessionRevoker
from contexts.identity.infrastructure.models import User


class Command(BaseCommand):
    help = "Attribue un rôle (student, mentor, admin) à un compte existant. Réservé à l'exploitation locale."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("email")
        parser.add_argument("role", choices=[r.value for r in Role])
        parser.add_argument("--superuser", action="store_true",
                            help="Avec le rôle admin : donne aussi l'accès à l'admin Django (/django-admin/).")

    def handle(self, *args: Any, **options: Any) -> None:
        user = User.objects.filter(email__iexact=options["email"].strip()).first()
        if user is None:
            raise CommandError("Aucun compte avec cette adresse : inscrivez-vous d'abord sur le site.")
        if options["superuser"] and options["role"] != "admin":
            raise CommandError("--superuser n'est possible qu'avec le rôle admin.")
        user.role = options["role"]
        user.is_superuser = options["role"] == "admin" and (options["superuser"] or user.is_superuser)
        user.save(update_fields=["role", "is_superuser", "updated_at"])
        JwtSessionRevoker().revoke_all(user.id)  # le nouveau rôle s'applique à la prochaine connexion
        self.stdout.write(self.style.SUCCESS(
            f"{user.email} est maintenant {user.role}{' (super admin)' if user.is_superuser else ''}. Reconnectez-vous."))
