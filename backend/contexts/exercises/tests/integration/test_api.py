import pytest

from contexts.exercises.infrastructure import container
from contexts.exercises.tests.fakes import FakeExecutor
from contexts.identity.tests.factories import PASSWORD, UserFactory

pytestmark = [pytest.mark.django_db, pytest.mark.integration]


@pytest.fixture
def executor():  # type: ignore[no-untyped-def]
    fake = FakeExecutor()
    container._ExecutorSlot.override = fake
    yield fake
    container._ExecutorSlot.override = None


def logged(make_client, role: str):  # type: ignore[no-untyped-def]
    user = UserFactory(role=role)
    c = make_client()
    assert c.post("/api/v1/auth/login/", {"email": user.email, "password": PASSWORD}, format="json").status_code == 200
    return c, user


def create_published(mentor):  # type: ignore[no-untyped-def]
    r = mentor.post("/api/v1/manage/exercises/", {
        "title": "Calculer un total", "student_filename": "calc.py", "starter_code": "def total():\n    pass\n",
        "solution_code": "SOLUTION SECRETE", "max_attempts": 2, "hints": ["Pensez à return"]}, format="json")
    assert r.status_code == 201, r.json()
    ex = r.json()
    mentor.post(f"/api/v1/manage/exercises/{ex['id']}/tests/", {"name": "Base", "content": "def test_a(): pass"}, format="json")
    mentor.post(f"/api/v1/manage/exercises/{ex['id']}/tests/",
                {"name": "Cachés", "content": "HIDDEN_TEST_BODY", "visibility": "hidden", "weight": 2}, format="json")
    assert mentor.post(f"/api/v1/manage/exercises/{ex['id']}/status/", {"status": "published"}, format="json").status_code == 200
    return ex


def test_full_student_flow_never_leaks_solution_or_hidden_tests(make_client, executor) -> None:  # type: ignore[no-untyped-def]
    mentor, _ = logged(make_client, "mentor")
    student, _ = logged(make_client, "student")
    ex = create_published(mentor)

    catalog = student.get("/api/v1/exercises/").json()
    assert [e["title"] for e in catalog] == ["Calculer un total"]
    ws = student.get(f"/api/v1/exercises/{ex['id']}/workspace/")
    body = ws.content.decode()
    assert ws.status_code == 200
    assert "SOLUTION SECRETE" not in body and "HIDDEN_TEST_BODY" not in body
    assert ws.json()["hidden_test_count"] == 1 and ws.json()["public_tests"][0]["content"] == "def test_a(): pass"

    assert student.put(f"/api/v1/exercises/{ex['id']}/draft/", {"code": "brouillon"}, format="json").status_code == 200
    assert student.post(f"/api/v1/exercises/{ex['id']}/runs/", {"passed": 1, "total": 2, "status": "completed"},
                        format="json").json()["verification"] == "client_reported"

    r = student.post(f"/api/v1/exercises/{ex['id']}/submit/", {"code": "pas encore"}, format="json")
    assert r.status_code == 201 and r.json()["submission"]["score"] == 50
    assert r.json()["submission"]["verification"] == "server_verified"
    assert "secret 42" not in r.content.decode()  # message d'un test caché
    sub_id = r.json()["submission"]["id"]
    assert student.get(f"/api/v1/submissions/{sub_id}/").json()["result"]["hidden"] == {"passed": 1, "total": 2}

    r = student.post(f"/api/v1/exercises/{ex['id']}/submit/", {"code": "OK", "final": True}, format="json")
    assert r.json()["submission"]["score"] == 100 and r.json()["locked"] is True
    assert student.put(f"/api/v1/exercises/{ex['id']}/draft/", {"code": "x"}, format="json").status_code == 409

    full = mentor.get(f"/api/v1/submissions/{sub_id}/").json()
    assert "files" in full["result"]
    listing = mentor.get(f"/api/v1/manage/exercises/{ex['id']}/submissions/").json()
    assert len(listing) == 2 and listing[0]["student_name"] and "@" in listing[0]["student_email"]


def test_quota_and_outage(make_client, executor) -> None:  # type: ignore[no-untyped-def]
    mentor, _ = logged(make_client, "mentor")
    student, stu = logged(make_client, "student")
    ex = create_published(mentor)
    executor.down = True
    r = student.post(f"/api/v1/exercises/{ex['id']}/submit/", {"code": "OK"}, format="json")
    assert r.status_code == 503 and r.json()["error"]["code"] == "execution_unavailable"
    executor.down = False
    for _ in range(2):
        assert student.post(f"/api/v1/exercises/{ex['id']}/submit/", {"code": "x"}, format="json").status_code == 201
    r = student.post(f"/api/v1/exercises/{ex['id']}/submit/", {"code": "x"}, format="json")
    assert r.status_code == 409 and r.json()["error"]["code"] == "attempts_exhausted"
    assert mentor.post(f"/api/v1/manage/exercises/{ex['id']}/students/{stu.id}/reopen/").status_code == 200
    assert student.post(f"/api/v1/exercises/{ex['id']}/submit/", {"code": "x"}, format="json").status_code == 201


def test_permissions(make_client, executor) -> None:  # type: ignore[no-untyped-def]
    mentor, _ = logged(make_client, "mentor")
    other, _ = logged(make_client, "mentor")
    student, _ = logged(make_client, "student")
    ex = create_published(mentor)
    assert student.get("/api/v1/manage/exercises/").status_code == 403
    hack = {"title": "Hack", "student_filename": "a.py"}
    assert student.post("/api/v1/manage/exercises/", hack, format="json").status_code == 403
    detail = other.get(f"/api/v1/manage/exercises/{ex['id']}/").json()
    assert detail["can_edit"] is False and detail["solution_code"] == "" and "content" not in detail["tests"][0]
    assert other.patch(f"/api/v1/manage/exercises/{ex['id']}/", {"title": "Volé", "version": 3}, format="json").status_code == 403
    assert mentor.post(f"/api/v1/exercises/{ex['id']}/submit/", {"code": "x"}, format="json").status_code == 403


def test_partial_update_and_optimistic_lock(make_client, executor) -> None:  # type: ignore[no-untyped-def]
    mentor, _ = logged(make_client, "mentor")
    ex = create_published(mentor)
    current = mentor.get(f"/api/v1/manage/exercises/{ex['id']}/").json()
    r = mentor.patch(f"/api/v1/manage/exercises/{ex['id']}/", {"title": "Nouveau titre", "version": current["version"]},
                     format="json")
    assert r.status_code == 200 and r.json()["solution_code"] == "SOLUTION SECRETE"
    r = mentor.patch(f"/api/v1/manage/exercises/{ex['id']}/", {"title": "Conflit", "version": current["version"]},
                     format="json")
    assert r.status_code == 409 and r.json()["error"]["code"] == "stale_version"


def test_drafts_are_hidden_from_students(make_client, executor) -> None:  # type: ignore[no-untyped-def]
    mentor, _ = logged(make_client, "mentor")
    student, _ = logged(make_client, "student")
    ex = mentor.post("/api/v1/manage/exercises/", {"title": "Brouillon", "student_filename": "a.py"}, format="json").json()
    assert student.get(f"/api/v1/exercises/{ex['id']}/workspace/").status_code == 404
    assert student.get("/api/v1/exercises/").json() == []


def test_close_reopen_and_soft_delete_keep_history(make_client, executor) -> None:  # type: ignore[no-untyped-def]
    from contexts.exercises.infrastructure.models import Exercise, Submission

    mentor, _ = logged(make_client, "mentor")
    student, _ = logged(make_client, "student")
    ex = create_published(mentor)
    assert student.post(f"/api/v1/exercises/{ex['id']}/submit/", {"code": "OK", "final": False}, format="json").status_code == 201
    # fermé : plus aucune soumission, même via l'API
    assert mentor.post(f"/api/v1/manage/exercises/{ex['id']}/active/", {"is_active": False}, format="json").status_code == 200
    r = student.post(f"/api/v1/exercises/{ex['id']}/submit/", {"code": "OK", "final": False}, format="json")
    assert r.status_code == 409 and r.json()["error"]["code"] == "submissions_closed"
    other, _ = logged(make_client, "mentor")
    assert other.post(f"/api/v1/manage/exercises/{ex['id']}/active/", {"is_active": True}, format="json").status_code == 403
    assert mentor.post(f"/api/v1/manage/exercises/{ex['id']}/active/", {"is_active": True}, format="json").json()["is_active"]
    # suppression douce : disparaît des listes, l'historique reste
    assert other.delete(f"/api/v1/manage/exercises/{ex['id']}/").status_code == 403
    assert mentor.delete(f"/api/v1/manage/exercises/{ex['id']}/").status_code == 204
    assert all(e["id"] != ex["id"] for e in student.get("/api/v1/exercises/").json())
    assert mentor.get(f"/api/v1/manage/exercises/{ex['id']}/").status_code == 404
    assert Exercise.all_objects.filter(pk=ex["id"], deleted_at__isnull=False).exists()
    sub = Submission.objects.get(exercise_id=ex["id"])
    assert student.get(f"/api/v1/submissions/{sub.id}/").status_code == 200  # résultat toujours consultable
