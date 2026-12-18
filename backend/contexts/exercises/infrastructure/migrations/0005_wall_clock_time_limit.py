"""Limite de temps mesurée sur l'horloge du serveur (revue de sécurité du 2026-12-18).

Avant, seul le temps d'onglet visible envoyé par le navigateur comptait. Pour ne pas faire expirer d'un coup
un travail en cours, son départ est recalé : maintenant moins le temps déjà passé.
"""

from datetime import timedelta

from django.db import migrations
from django.utils import timezone


def recalibrate(apps, schema_editor):  # type: ignore[no-untyped-def]
    Workspace = apps.get_model("exercises", "Workspace")
    now = timezone.now()
    rows = Workspace.objects.filter(locked=False, exercise__time_limit_minutes__isnull=False,
                                    started_at__isnull=False).only("id", "time_spent_seconds")
    for row in rows.iterator():
        Workspace.objects.filter(pk=row.pk).update(started_at=now - timedelta(seconds=row.time_spent_seconds))


class Migration(migrations.Migration):
    dependencies = [("exercises", "0004_student_analyzer_starter")]
    operations = [migrations.RunPython(recalibrate, migrations.RunPython.noop)]
