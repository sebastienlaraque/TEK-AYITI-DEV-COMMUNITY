"""Exercice 06 « Student Analyzer » : description française et code de départ `analyze_students`.

La migration 0003 ne reconnaissait pas un titre écrit avec des tirets bas (`exercice_06_student_analyzer`).
Ici, le titre est normalisé avant la comparaison. Seuls `short_description`, `instructions` et, s'il ne
définit pas déjà `analyze_students`, `starter_code` changent : tests, solution, statut et soumissions restent intacts.
"""

import importlib
import re

from django.db import migrations
from django.db.models import F
from django.utils import timezone

STARTER = '''def analyze_students(students):
    result = {
        "count": 0,
        "averages": {},
        "grades": {},
        "top_student": None,
        "class_average": 0,
        "passed": [],
        "failed": []
    }

    return result
'''

TITLES = ("student analyzer", "analyse des résultats des étudiants")


def _spec() -> dict[str, object]:
    prev = importlib.import_module("contexts.exercises.infrastructure.migrations.0003_french_exercise_descriptions")
    return next(s for s in prev.SPECS if s["marker"] == "analyze_students")


def _is_target(title: str, haystack: str) -> bool:
    t = re.sub(r"[_\-]+", " ", title.casefold())
    return any(alias in t for alias in TITLES) or re.search(r"\banalyze_students\b", haystack) is not None


def forwards(apps, schema_editor):  # type: ignore[no-untyped-def]
    Exercise = apps.get_model("exercises", "Exercise")
    TestFile = apps.get_model("exercises", "TestFile")
    spec = _spec()
    updated = 0
    for ex in Exercise.objects.filter(deleted_at__isnull=True):
        tests = "\n".join(TestFile.objects.filter(exercise_id=ex.id).values_list("content", flat=True))
        if not _is_target(ex.title, "\n".join([ex.starter_code, ex.solution_code, tests])):
            continue
        changes: dict[str, object] = {}
        if ex.short_description != spec["short"]:
            changes["short_description"] = spec["short"]
        if ex.instructions != spec["instructions"]:
            changes["instructions"] = spec["instructions"]
        if not re.search(r"\bdef\s+analyze_students\s*\(", ex.starter_code):
            changes["starter_code"] = STARTER
        if not changes:
            continue
        Exercise.objects.filter(pk=ex.pk).update(**changes, version=F("version") + 1, updated_at=timezone.now())
        updated += 1
    if updated:
        print(f"\n  Student Analyzer : {updated} exercice(s) mis à jour.")


class Migration(migrations.Migration):

    dependencies = [
        ("exercises", "0003_french_exercise_descriptions"),
    ]

    operations = [
        migrations.RunPython(forwards, migrations.RunPython.noop),
    ]
