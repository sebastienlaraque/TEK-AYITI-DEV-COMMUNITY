import importlib

import pytest
from django.apps import apps

from contexts.exercises.infrastructure.models import Exercise, TestFile
from contexts.identity.tests.factories import UserFactory

pytestmark = [pytest.mark.django_db, pytest.mark.integration]

mig = importlib.import_module("contexts.exercises.infrastructure.migrations.0004_student_analyzer_starter")


def make(author, title: str, starter: str = "", test: str = ""):  # type: ignore[no-untyped-def]
    ex = Exercise.objects.create(author=author, title=title, student_filename="solution.py", status="published",
                                 short_description="old", instructions="old", starter_code=starter, solution_code="SOL")
    if test:
        TestFile.objects.create(exercise=ex, name="t", content=test, visibility="hidden")
    return ex


def test_underscore_title_gets_description_and_starter_only() -> None:
    author = UserFactory(role="mentor")
    target = make(author, "exercice_06_student_analyzer", test="def test_x(): pass\n")
    other = make(author, "Autre exercice", starter="def total(): pass\n")

    mig.forwards(apps, None)

    target.refresh_from_db()
    other.refresh_from_db()
    assert target.starter_code == mig.STARTER
    assert target.instructions.startswith("### Description\nÉcrivez une fonction `analyze_students(students)`")
    assert (target.status, target.solution_code, target.version) == ("published", "SOL", 2)
    assert TestFile.objects.get(exercise=target).content == "def test_x(): pass\n"
    assert (other.instructions, other.starter_code, other.version) == ("old", "def total(): pass\n", 1)


def test_existing_starter_is_kept_and_rerun_is_idempotent() -> None:
    author = UserFactory(role="mentor")
    starter = "def analyze_students(students):\n    pass\n"
    ex = make(author, "Student Analyzer", starter=starter)

    mig.forwards(apps, None)
    mig.forwards(apps, None)

    ex.refresh_from_db()
    assert ex.starter_code == starter
    assert ex.version == 2
    compile(mig.STARTER, "solution.py", "exec")
