import pytest

pytestmark = [pytest.mark.django_db, pytest.mark.integration]


def test_folders_tree_and_placement(login_as, published_exercise) -> None:  # type: ignore[no-untyped-def]
    mentor, _, ex_id = published_exercise
    r = mentor.post("/api/v1/manage/folders/", {"name": "Python 1"}, format="json")
    assert r.status_code == 201, r.json()
    root = r.json()["id"]
    sub = mentor.post("/api/v1/manage/folders/", {"name": "Chapitre 1", "parent_id": root}, format="json").json()["id"]
    assert mentor.put(f"/api/v1/manage/exercises/{ex_id}/folder/", {"folder_id": sub}, format="json").status_code == 204
    # cycle refusé
    r = mentor.patch(f"/api/v1/manage/folders/{root}/", {"parent_id": sub}, format="json")
    assert r.status_code == 400 and r.json()["error"]["code"] == "validation_error"

    student, _ = login_as("student")
    tree = student.get("/api/v1/learning/tree/").json()
    assert {f["name"] for f in tree["folders"]} == {"Python 1", "Chapitre 1"}
    assert tree["exercises"][0]["folder_id"] == sub and tree["exercises"][0]["state"] == "todo"
    assert all(not f["can_edit"] for f in tree["folders"])
    # un étudiant ne crée pas de dossier ; un autre professeur ne modifie pas celui d'un collègue
    assert student.post("/api/v1/manage/folders/", {"name": "X"}, format="json").status_code == 403
    other, _ = login_as("mentor")
    assert other.delete(f"/api/v1/manage/folders/{root}/").status_code == 403
    # supprimer un dossier ne perd aucun exercice : ils remontent d'un niveau
    assert mentor.delete(f"/api/v1/manage/folders/{sub}/").json() == {"exercises_moved": 1}
    assert student.get("/api/v1/learning/tree/").json()["exercises"][0]["folder_id"] == root


def test_progress_leaderboard_and_tracking(login_as, published_exercise) -> None:  # type: ignore[no-untyped-def]
    from django.utils import timezone

    from contexts.exercises.infrastructure.models import Submission

    mentor, mentor_user, ex_id = published_exercise
    alice, alice_user = login_as("student", full_name="Alice Test")
    bob, bob_user = login_as("student", full_name="Bob Test")
    for user, score in ((alice_user, 100), (bob_user, 50)):
        Submission.objects.create(student=user, exercise_id=ex_id, code="x", score=score, results={},
                                  created_at=timezone.now())
    p = alice.get("/api/v1/learning/progress/").json()
    assert p["summary"]["done"] == 1 and p["summary"]["percent"] == 100
    assert mentor.get("/api/v1/learning/progress/").status_code == 403

    lb = bob.get("/api/v1/learning/leaderboard/").json()
    assert [(r["full_name"], r["rank"]) for r in lb["rows"]] == [("Alice Test", 1), ("Bob Test", 2)]
    assert lb["me"]["full_name"] == "Bob Test" and lb["me"]["me"]

    students = mentor.get("/api/v1/tracking/students/").json()
    assert {s["full_name"] for s in students} == {"Alice Test", "Bob Test"}
    detail = mentor.get(f"/api/v1/tracking/students/{alice_user.id}/").json()
    assert detail["exercises"][0]["best_score"] == 100
    other, _ = login_as("mentor")  # ses exercices n'ont pas d'étudiants : il ne voit pas Alice
    assert other.get("/api/v1/tracking/students/").json() == []
    assert other.get(f"/api/v1/tracking/students/{alice_user.id}/").status_code == 404
    assert mentor.get("/api/v1/tracking/teachers/").status_code == 403
    admin, _ = login_as("admin")
    teachers = admin.get("/api/v1/tracking/teachers/").json()
    row = next(t for t in teachers if t["id"] == str(mentor_user.id))
    assert row["published"] == 1 and row["submissions_received"] == 2 and row["average_score"] == 75.0
    assert alice.get("/api/v1/tracking/students/").status_code == 403


def test_live_tracking(login_as, published_exercise) -> None:  # type: ignore[no-untyped-def]
    mentor, _, ex_id = published_exercise
    student, _ = login_as("student", full_name="Carla Live")
    student.get(f"/api/v1/exercises/{ex_id}/workspace/")
    student.put(f"/api/v1/exercises/{ex_id}/draft/", {"code": "print('en cours')"}, format="json")
    live = mentor.get(f"/api/v1/manage/exercises/{ex_id}/live/").json()
    assert live["students"][0]["student_name"] == "Carla Live" and "en cours" in live["students"][0]["code"]
    assert student.get(f"/api/v1/manage/exercises/{ex_id}/live/").status_code == 403
