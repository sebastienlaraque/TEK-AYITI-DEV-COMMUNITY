"""Inscriptions soumises à validation (revue de sécurité du 2026-12-18).

Sans validation, un inconnu pouvait créer un compte élève et faire exécuter du code par le serveur.
La migration active le réglage une fois ; un administrateur peut ensuite le désactiver dans les réglages.
"""

from django.db import migrations


def enable(apps, schema_editor):  # type: ignore[no-untyped-def]
    Setting = apps.get_model("shared", "Setting")
    Setting.objects.update_or_create(key="require_registration_approval", defaults={"value": "true"})


class Migration(migrations.Migration):
    dependencies = [("shared", "0004_cache_table")]
    operations = [migrations.RunPython(enable, migrations.RunPython.noop)]
