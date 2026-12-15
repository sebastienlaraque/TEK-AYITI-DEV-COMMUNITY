"""Table du cache partagé (limites de débit communes à tous les processus) : voir CACHES dans settings."""

from django.core.management import call_command
from django.db import migrations


def create_cache_table(apps, schema_editor):  # type: ignore[no-untyped-def]
    call_command("createcachetable", verbosity=0)  # idempotent ; ne fait rien pour un cache non base de données


class Migration(migrations.Migration):
    dependencies = [("shared", "0003_audit_without_emails")]

    operations = [migrations.RunPython(create_cache_table, migrations.RunPython.noop)]
