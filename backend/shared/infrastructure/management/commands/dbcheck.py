from typing import Any

from django.core.management.base import BaseCommand
from django.db import connection


class Command(BaseCommand):
    help = "Vérifie la connexion Django → PostgreSQL et liste les tables (sans afficher d'identifiants)."

    def handle(self, *args: Any, **options: Any) -> None:
        with connection.cursor() as cur:
            cur.execute("select version(), current_database(), current_user")
            version, db, user = cur.fetchone()
            cur.execute("select rolsuper from pg_roles where rolname = current_user")
            (is_super,) = cur.fetchone()
        tables = sorted(connection.introspection.table_names())
        self.stdout.write(f"Connexion OK : base={db} utilisateur={user} superuser={is_super}")
        self.stdout.write(f"{version.split(',')[0]}")
        self.stdout.write(f"{len(tables)} tables : {', '.join(tables)}")
        if is_super:
            self.stderr.write("ATTENTION : le compte applicatif est SUPERUSER.")
