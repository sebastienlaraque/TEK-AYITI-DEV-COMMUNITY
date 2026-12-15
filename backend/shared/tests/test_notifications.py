import pytest

from contexts.exercises.infrastructure.models import Exercise, TestFile
from contexts.identity.tests.factories import UserFactory
from shared.infrastructure import notifications
from shared.infrastructure.models import Notification

pytestmark = [pytest.mark.django_db, pytest.mark.integration]


def titles(user) -> list[str]:  # type: ignore[no-untyped-def]
    return list(Notification.objects.filter(user_id=user.id).values_list("title", flat=True))


def test_publishing_an_exercise_notifies_active_students_only(login_as) -> None:  # type: ignore[no-untyped-def]
    mentor_client, mentor = login_as("mentor")
    student = UserFactory(role="student")
    pending = UserFactory(role="student", status="pending")
    ex = Exercise.objects.create(author=mentor, title="Collatz", student_filename="s.py", short_description="Suite")
    TestFile.objects.create(exercise=ex, name="t", content="def test_a(): pass\n", visibility="public")

    r = mentor_client.post(f"/api/v1/manage/exercises/{ex.id}/status/", {"status": "published"}, format="json")
    assert r.status_code == 200
    assert titles(student) == ["Nouvel exercice : Collatz"]
    assert titles(pending) == [] and titles(mentor) == []
    n = Notification.objects.get(user_id=student.id)
    assert n.link == f"/exercices/{ex.id}" and n.body == "Suite"


def test_messages_notify_the_other_side_and_the_bell_api(login_as) -> None:  # type: ignore[no-untyped-def]
    mentor_client, mentor = login_as("mentor")
    student_client, student = login_as("student")
    ex = Exercise.objects.create(author=mentor, title="Somme", student_filename="s.py", status="published")
    r = student_client.post(f"/api/v1/exercises/{ex.id}/messages/", {"content": "Je bloque"}, format="json")
    assert r.status_code == 201
    assert titles(mentor) == [f"Nouveau message de {student.full_name}"] and titles(student) == []
    assert Notification.objects.get(user_id=mentor.id).link == f"/messages/{ex.id}?etudiant={student.id}"

    r = mentor_client.post(f"/api/v1/exercises/{ex.id}/messages/", {"content": "Regarde la boucle",
                                                                       "student_id": str(student.id)}, format="json")
    assert r.status_code == 201
    bell = student_client.get("/api/v1/notifications/").json()
    assert bell["unread"] == 1 and bell["results"][0]["link"] == f"/messages/{ex.id}"
    assert bell["results"][0]["read"] is False and "Regarde la boucle" in bell["results"][0]["body"]

    assert student_client.post("/api/v1/notifications/read/", {}, format="json").status_code == 204
    assert student_client.get("/api/v1/notifications/").json()["unread"] == 0
    assert mentor_client.get("/api/v1/notifications/").json()["unread"] == 1  # chacun ne voit que les siennes
    other = mentor_client.get("/api/v1/notifications/").json()["results"][0]["id"]
    student_client.post("/api/v1/notifications/read/", {"ids": [other]}, format="json")
    assert mentor_client.get("/api/v1/notifications/").json()["unread"] == 1  # pas lisible par un autre


def test_admin_actions_notify_the_account(login_as) -> None:  # type: ignore[no-untyped-def]
    admin_client, _ = login_as("admin")
    user = UserFactory(role="student", status="pending")
    admin_client.post(f"/api/v1/users/{user.id}/status/", {"status": "active"}, format="json")
    admin_client.post(f"/api/v1/users/{user.id}/role/", {"role": "mentor"}, format="json")
    admin_client.post(f"/api/v1/users/{user.id}/password-reset/")
    assert set(titles(user)) == {"Votre compte est actif", "Votre rôle est maintenant : professeur",
                                 "Votre mot de passe a été réinitialisé par un administrateur"}


def test_a_notification_failure_never_breaks_the_action(login_as, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    def boom(*_a, **_k):  # type: ignore[no-untyped-def]
        raise RuntimeError("base indisponible")

    monkeypatch.setattr(notifications, "create", boom)
    admin_client, _ = login_as("admin")
    user = UserFactory(role="student")
    r = admin_client.post(f"/api/v1/users/{user.id}/role/", {"role": "mentor"}, format="json")
    assert r.status_code == 200 and r.json()["role"] == "mentor"


def test_old_read_notifications_are_purged(login_as) -> None:  # type: ignore[no-untyped-def]
    from datetime import timedelta

    from django.utils import timezone

    client, user = login_as("student")
    notifications.create([user.id], "x", "Ancienne")
    notifications.create([user.id], "x", "Récente")
    old = timezone.now() - timedelta(days=notifications.KEEP_DAYS + 1)
    Notification.objects.filter(title="Ancienne").update(created_at=old, read_at=old)
    assert [r["title"] for r in client.get("/api/v1/notifications/").json()["results"]] == ["Récente"]
