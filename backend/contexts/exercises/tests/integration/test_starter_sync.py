import pytest

from contexts.exercises.infrastructure.models import Exercise, Workspace
from contexts.identity.tests.factories import UserFactory

pytestmark = [pytest.mark.django_db, pytest.mark.integration]

OLD, NEW = "def f():\n    pass\n", "def f(x):\n    return x\n"


def test_teacher_edit_updates_only_untouched_workspaces(login_as) -> None:  # type: ignore[no-untyped-def]
    client, mentor = login_as("mentor")
    ex = Exercise.objects.create(author=mentor, title="Fonction f", student_filename="s.py", status="published", starter_code=OLD)
    fresh = Workspace.objects.create(student=UserFactory(), exercise=ex, code=OLD)
    mine = Workspace.objects.create(student=UserFactory(), exercise=ex, code="def f():\n    return 1\n")
    done = Workspace.objects.create(student=UserFactory(), exercise=ex, code=OLD, locked=True)

    r = client.patch(f"/api/v1/manage/exercises/{ex.id}/", {"version": ex.version, "starter_code": NEW}, format="json")
    assert r.status_code == 200, r.json()
    for w in (fresh, mine, done):
        w.refresh_from_db()
    assert fresh.code == NEW
    assert mine.code == "def f():\n    return 1\n" and done.code == OLD
