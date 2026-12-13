import ast
import importlib
import re

import pytest
from django.apps import apps

from contexts.exercises.infrastructure.models import Exercise, TestFile
from contexts.identity.tests.factories import UserFactory

pytestmark = [pytest.mark.django_db, pytest.mark.integration]

mig = importlib.import_module("contexts.exercises.infrastructure.migrations.0003_french_exercise_descriptions")


def make(author, title: str, test: str = "", **kw):  # type: ignore[no-untyped-def]
    ex = Exercise.objects.create(author=author, title=title, student_filename="solution.py",
                                 short_description="old", instructions="old", solution_code="SOL", **kw)
    if test:
        TestFile.objects.create(exercise=ex, name="t", content=test, visibility="hidden")
    return ex


def test_updates_only_description_fields_of_recognised_exercises() -> None:
    author = UserFactory(role="mentor")
    by_title = make(author, "Decimal to Binary", status="published")
    by_test = make(author, "Exercice 9", "from solution import collatz_steps\n")
    other = make(author, "Autre exercice", "from solution import total\n")

    mig.forwards(apps, None)

    by_title.refresh_from_db()
    by_test.refresh_from_db()
    other.refresh_from_db()
    assert by_title.instructions.startswith("### Description\nÉcrivez une fonction `decimal_to_binary(n)`")
    assert by_title.status == "published" and by_title.solution_code == "SOL" and by_title.version == 2
    assert "collatz_steps(6)   # 8" in by_test.instructions
    assert TestFile.objects.get(exercise=by_test).content == "from solution import collatz_steps\n"
    assert (other.short_description, other.instructions, other.version) == ("old", "old", 1)


def test_every_description_is_structured_and_its_python_examples_parse() -> None:
    assert len(mig.SPECS) == 10
    for spec in mig.SPECS:
        text = spec["instructions"]
        assert len(spec["short"]) <= 300
        assert re.findall(r"^### (.+)$", text, re.M)[:3] == ["Description", "Consignes", "Exemples"]
        for block in re.findall(r"```python\n(.*?)```", text, re.S):
            ast.parse(block)
