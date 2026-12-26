"""Base partagée avec le nouveau backend : Django doit pouvoir redémarrer après la reprise par Alembic."""

import pytest
from django.core.management import CommandError, call_command
from django.db import connection
from django.db.migrations.recorder import MigrationRecorder

from contexts.identity.infrastructure.models import User

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def real_migrations(settings) -> None:
    settings.MIGRATION_MODULES = {}  # la suite tourne avec --no-migrations : ici, les vraies migrations sont testées

# Tables supprimées par la migration Alembic 0003 (0003_drop_django_internals) du nouveau backend.
DROPPED = [
    "token_blacklist_blacklistedtoken", "token_blacklist_outstandingtoken", "django_admin_log", "django_session",
    "django_cache", "identity_user_groups", "identity_user_user_permissions", "auth_group_permissions",
    "auth_permission", "auth_group", "django_content_type", "django_migrations",
]


def tables() -> set[str]:
    with connection.cursor() as cursor:
        return set(connection.introspection.table_names(cursor))


def simulate_takeover() -> None:
    with connection.cursor() as cursor:
        cursor.execute("SET CONSTRAINTS ALL IMMEDIATE")
        for table in DROPPED:
            cursor.execute(f"DROP TABLE IF EXISTS {table} CASCADE")
        cursor.execute("CREATE TABLE alembic_version (version_num varchar(32) PRIMARY KEY)")


def test_restores_django_tables_and_keeps_data() -> None:
    user = User.objects.create_user("eleve@exemple.org", "Mot-de-passe-solide-42", full_name="Élève Test")
    before = tables()
    simulate_takeover()

    call_command("restore_django_tables")
    call_command("migrate", interactive=False, verbosity=0)

    assert before <= tables()
    assert User.objects.get(pk=user.pk).email == "eleve@exemple.org"
    call_command("migrate", check_unapplied=True, verbosity=0)  # plus rien à appliquer


def test_does_nothing_when_history_is_present() -> None:
    simulate_takeover()
    recorder = MigrationRecorder(connection)
    recorder.ensure_schema()
    recorder.record_applied("identity", "0001_initial")
    before = tables()
    call_command("restore_django_tables")
    assert tables() == before
    assert list(recorder.applied_migrations()) == [("identity", "0001_initial")]


def test_stops_without_change_when_schema_is_incomplete() -> None:
    simulate_takeover()
    with connection.cursor() as cursor:
        cursor.execute("ALTER TABLE identity_user DROP COLUMN session_version")
    before = tables()
    with pytest.raises(CommandError, match="identity_user.session_version"):
        call_command("restore_django_tables")
    assert tables() == before
