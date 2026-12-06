import pytest

from contexts.admin_content.tests.unit.test_generation import demo_files
from contexts.exercises.infrastructure import container as exercises_container
from contexts.exercises.infrastructure.models import Exercise
from contexts.exercises.tests.fakes import FakeExecutor
from contexts.learning.infrastructure.models import ExercisePlacement, Folder
from shared.infrastructure.models import AuditLog

pytestmark = [pytest.mark.django_db, pytest.mark.integration]


@pytest.fixture
def executor():  # type: ignore[no-untyped-def]
    fake = FakeExecutor()
    exercises_container._ExecutorSlot.override = fake
    yield fake
    exercises_container._ExecutorSlot.override = None


def test_report_and_moderation(login_as) -> None:  # type: ignore[no-untyped-def]
    author, _ = login_as("student")
    topic = author.post("/api/v1/community/topics/", {"title": "Contenu douteux", "body": "spam"}, format="json").json()
    reporter, _ = login_as("student")
    assert reporter.post("/api/v1/reports/", {"target_type": "topic", "target_id": topic["id"], "reason": "Spam"},
                         format="json").status_code == 201
    reporter.post("/api/v1/reports/", {"target_type": "topic", "target_id": topic["id"], "reason": "Encore"}, format="json")
    assert reporter.post("/api/v1/reports/", {"target_type": "nope", "target_id": topic["id"], "reason": "xxx"},
                         format="json").status_code == 400
    assert reporter.get("/api/v1/moderation/reports/").status_code == 403

    mentor, _ = login_as("mentor")
    queue = mentor.get("/api/v1/moderation/reports/").json()
    assert len(queue) == 1 and queue[0]["content"]["excerpt"].startswith("Contenu douteux")
    r = mentor.post(f"/api/v1/moderation/reports/{queue[0]['id']}/resolve/", {"decision": "hide"}, format="json")
    assert r.json()["status"] == "resolved"
    assert reporter.get(f"/api/v1/community/topics/{topic['id']}/").status_code == 403
    assert mentor.post(f"/api/v1/moderation/reports/{queue[0]['id']}/resolve/", {"decision": "hide"},
                       format="json").status_code == 409
    assert AuditLog.objects.filter(action="moderation.hide").exists()


def test_dashboard_settings_audit_and_registration_approval(login_as, client) -> None:  # type: ignore[no-untyped-def]
    admin, _ = login_as("admin")
    mentor, _ = login_as("mentor")
    assert mentor.get("/api/v1/admin/dashboard/").status_code == 403
    d = admin.get("/api/v1/admin/dashboard/").json()
    assert d["users_by_role"]["admin"] == 1 and len(d["daily_submissions"]) == 7 and d["online_now"] >= 1

    assert admin.put("/api/v1/admin/settings/", {"require_registration_approval": True}, format="json").json() == {
        "require_registration_approval": True}
    r = client.post("/api/v1/auth/register/", {"email": "new@example.com", "full_name": "Nouvel Étudiant",
                                               "password": "Kokoye-Lanmè-2026!"}, format="json")
    assert r.status_code == 201 and r.json()["pending"] and "tek_access" not in r.cookies
    assert client.get("/api/v1/me/").status_code in (401, 403)

    audit = admin.get("/api/v1/admin/audit/?action=settings").json()
    assert audit["count"] == 1 and audit["results"][0]["detail"] == "require_registration_approval=true"


def test_import_preview_apply_and_generate(login_as, executor) -> None:  # type: ignore[no-untyped-def]
    mentor, user = login_as("mentor")
    preview = mentor.post("/api/v1/manage/import/preview/", {"files": demo_files()}, format="json")
    assert preview.status_code == 200, preview.json()
    exercises = preview.json()["exercises"]
    assert all("content" not in t for e in exercises for t in e["tests"])  # aperçu léger, sans contenu des tests
    first = exercises[0]["key"]
    overrides = {e["key"]: {"include": e["key"] == first} for e in exercises}
    overrides[first]["title"] = "Mon titre importé"
    r = mentor.post("/api/v1/manage/import/apply/", {"files": demo_files(), "overrides": overrides, "publish": True},
                    format="json")
    assert r.status_code == 201, r.json()
    created = r.json()["created"]
    assert len(created) == 1 and created[0]["title"] == "Mon titre importé" and created[0]["status"] == "published"
    ex = Exercise.objects.get(pk=created[0]["id"])
    assert ex.author_id == user.id and ex.test_files.count() >= 1
    assert ExercisePlacement.objects.filter(exercise=ex).exists() and Folder.objects.filter(name="Python 1").exists()

    g = mentor.post("/api/v1/manage/generate/", {"content": "from m import f\n\ndef test_a():\n    assert f(2) == 4\n"},
                    format="json").json()
    assert g["student_filename"] == "m.py" and "def f" in g["starter_code"]
    student, _ = login_as("student")
    assert student.post("/api/v1/manage/generate/", {"content": "x"}, format="json").status_code == 403
    assert mentor.post("/api/v1/manage/import/preview/", {"files": []}, format="json").status_code == 400
