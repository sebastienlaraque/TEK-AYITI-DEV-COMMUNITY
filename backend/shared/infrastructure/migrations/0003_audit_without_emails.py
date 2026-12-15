"""Le journal d'audit ne conserve plus d'adresse e-mail : colonne actor_email supprimée et adresses déjà écrites
dans `detail` effacées (elles restaient visibles même après la suppression du compte)."""

import re

from django.db import migrations

_EMAIL = re.compile(r"[^\s@<>]+@[^\s@<>]+\.[^\s@<>]+")


def scrub_details(apps, schema_editor):  # type: ignore[no-untyped-def]
    AuditLog = apps.get_model("shared", "AuditLog")
    for row in AuditLog.objects.filter(detail__contains="@").only("id", "detail").iterator():
        clean = _EMAIL.sub("", row.detail).strip()
        AuditLog.objects.filter(pk=row.pk).update(detail=clean)


class Migration(migrations.Migration):

    dependencies = [
        ("shared", "0002_notifications"),
    ]

    operations = [
        migrations.RunPython(scrub_details, migrations.RunPython.noop),
        migrations.RemoveField(
            model_name="auditlog",
            name="actor_email",
        ),
    ]
