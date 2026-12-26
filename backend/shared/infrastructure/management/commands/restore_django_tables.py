"""Recrée les tables internes de Django quand la base a été reprise par le nouveau backend (Alembic).

Le nouveau backend (dépôt dec-comminity) partage la même base. Sa migration 0003 a supprimé les tables internes de
Django, dont l'historique `django_migrations` : au démarrage suivant, `migrate` voulait tout recréer et échouait
(« relation "identity_login_failure" already exists »).

Cette commande, lancée avant `migrate`, ne modifie et ne supprime aucune table de l'application :
1. elle ne fait rien si l'historique de Django est présent, ou si la base n'a jamais été reprise ;
2. elle vérifie que toutes les tables et colonnes attendues existent, sinon elle s'arrête ;
3. elle recrée les tables manquantes de Django et note comme appliquées les migrations déjà présentes dans la base.
`migrate` crée ensuite le reste (sessions, admin, liste noire des jetons).
"""

from typing import Any

from django.apps import apps
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction
from django.db.migrations.loader import MigrationLoader
from django.db.migrations.recorder import MigrationRecorder

# Applications du projet : leurs tables ont été conservées par le nouveau backend.
PROJECT_APPS = {"admin_content", "community", "exercises", "identity", "learning", "projects", "shared"}


class Command(BaseCommand):
    help = "Recrée les tables internes de Django supprimées par la reprise Alembic (sans effet sinon)."

    def handle(self, *args: Any, **options: Any) -> None:
        recorder = MigrationRecorder(connection)
        if any(app in PROJECT_APPS for app, _ in recorder.applied_migrations()):
            self.stdout.write("Historique des migrations Django présent : rien à faire.")
            return
        if "alembic_version" not in self.tables():
            self.stdout.write("Base jamais reprise par Alembic : rien à faire.")
            return

        missing = self.missing_schema()
        if missing:
            raise CommandError("Schéma incomplet, rien n'a été modifié. Manquant : " + ", ".join(missing))

        # Tables de Django sans lien avec l'application, nécessaires aux deux tables de liaison ci-dessous.
        call_command("migrate", "contenttypes", interactive=False, verbosity=0)
        call_command("migrate", "auth", interactive=False, verbosity=0)
        call_command("createcachetable", verbosity=0)

        loader = MigrationLoader(connection)
        user = apps.get_model("identity", "User")
        with transaction.atomic():
            existing = self.tables()
            with connection.schema_editor() as editor:
                for field in user._meta.local_many_to_many:
                    through = field.remote_field.through
                    assert through is not None  # noqa: S101 - toujours défini une fois les modèles chargés
                    if through._meta.db_table not in existing:
                        editor.create_model(through)
            names = sorted(key for key in loader.disk_migrations if key[0] in PROJECT_APPS)
            for app, name in names:
                recorder.record_applied(app, name)
        self.stdout.write(self.style.SUCCESS(f"Tables de Django recréées ({len(names)} migrations déjà en place)."))

    def tables(self) -> set[str]:
        with connection.cursor() as cursor:
            return set(connection.introspection.table_names(cursor))

    def missing_schema(self) -> list[str]:
        """Tables et colonnes attendues par les modèles du projet mais absentes de la base."""
        existing = self.tables()
        missing: list[str] = []
        for label in sorted(PROJECT_APPS):
            for model in apps.get_app_config(label).get_models():
                table = model._meta.db_table
                if table not in existing:
                    missing.append(table)
                    continue
                with connection.cursor() as cursor:
                    columns = {c.name for c in connection.introspection.get_table_description(cursor, table)}
                missing += [f"{table}.{f.column}" for f in model._meta.local_concrete_fields if f.column not in columns]
        return missing
