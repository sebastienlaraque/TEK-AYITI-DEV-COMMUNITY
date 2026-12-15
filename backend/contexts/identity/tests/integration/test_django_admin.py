import io

import pytest
from django.contrib.auth import authenticate
from django.core.management import call_command
from django.test import Client

from contexts.identity.infrastructure.models import LoginFailure, User
from contexts.identity.infrastructure.repositories import DjangoUserRepository
from contexts.identity.tests.factories import PASSWORD, UserFactory

pytestmark = [pytest.mark.django_db, pytest.mark.integration]


def test_create_superuser_is_platform_admin() -> None:
    u = User.objects.create_superuser("Root@Example.com", PASSWORD, full_name="Super Admin")
    assert u.email == "root@example.com" and u.role == "admin" and u.is_superuser and u.is_staff


def test_create_superuser_rejects_weak_password() -> None:
    with pytest.raises(ValueError):
        User.objects.create_superuser("root@example.com", "court", full_name="Super Admin")


def test_admin_login_only_for_superusers() -> None:
    UserFactory(email="admin@example.com", role="admin", is_superuser=True)
    UserFactory(email="plain-admin@example.com", role="admin")
    UserFactory(email="student@example.com", is_superuser=True)  # incohérent : refusé quand même
    assert authenticate(None, username="admin@example.com", password=PASSWORD) is not None
    assert authenticate(None, username="plain-admin@example.com", password=PASSWORD) is None
    assert authenticate(None, username="student@example.com", password=PASSWORD) is None


def test_admin_login_is_throttled() -> None:
    UserFactory(email="admin@example.com", role="admin", is_superuser=True)
    for _ in range(5):
        assert authenticate(None, username="admin@example.com", password="mauvais-mot-de-passe") is None
    assert LoginFailure.objects.filter(key="email:admin@example.com").exists()
    assert authenticate(None, username="admin@example.com", password=PASSWORD) is None  # verrouillé


def test_admin_site_reachable_by_superuser() -> None:
    UserFactory(email="admin@example.com", role="admin", is_superuser=True)
    c = Client()
    assert c.get("/django-admin/").status_code == 302  # vers la page de connexion
    assert c.login(username="admin@example.com", password=PASSWORD)
    assert c.get("/django-admin/").status_code == 200
    assert c.get("/django-admin/identity/user/").status_code == 200
    assert c.get("/django-admin/exercises/exercise/").status_code == 200


def test_demotion_removes_superuser() -> None:
    row = UserFactory(role="admin", is_superuser=True)
    repo = DjangoUserRepository()
    user = repo.get(row.pk)
    assert user is not None
    from contexts.identity.domain.model import Role
    user.role = Role.MENTOR
    repo.save(user)
    row.refresh_from_db()
    assert not row.is_superuser


def test_set_role_superuser_flag() -> None:
    row = UserFactory(email="me@example.com")
    call_command("set_role", "me@example.com", "admin", "--superuser")
    row.refresh_from_db()
    assert row.role == "admin" and row.is_superuser and row.is_staff


def test_ensure_superadmin(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setenv("SUPERADMIN_EMAIL", "Boss@Example.com")
    monkeypatch.setenv("SUPERADMIN_PASSWORD", "court")
    call_command("ensure_superadmin")
    assert not User.objects.filter(is_superuser=True).exists()  # mot de passe refusé : rien de créé, pas d'erreur
    monkeypatch.setenv("SUPERADMIN_PASSWORD", PASSWORD)
    out = io.StringIO()
    call_command("ensure_superadmin", stdout=out)
    assert "boss@example.com" not in out.getvalue() and "b***@e***.com" in out.getvalue()  # adresse masquée
    u = User.objects.get(email="boss@example.com")
    assert u.is_superuser and u.role == "admin"
    monkeypatch.setenv("SUPERADMIN_EMAIL", "other@example.com")
    call_command("ensure_superadmin")  # idempotent : un super admin existe déjà
    assert User.objects.filter(is_superuser=True).count() == 1


def test_ensure_superadmin_can_reset_a_lost_password(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    from django.utils import timezone
    monkeypatch.setenv("SUPERADMIN_EMAIL", "boss@example.com")
    monkeypatch.setenv("SUPERADMIN_PASSWORD", PASSWORD)
    call_command("ensure_superadmin")
    LoginFailure.objects.create(key="email:boss@example.com", count=9, window_start=timezone.now())
    LoginFailure.objects.create(key="email:autre@example.com", count=1, window_start=timezone.now())
    new = PASSWORD + "-Nouveau9"
    monkeypatch.setenv("SUPERADMIN_PASSWORD", new)
    call_command("ensure_superadmin")  # sans le drapeau : jamais de changement
    assert User.objects.get(email="boss@example.com").check_password(PASSWORD)
    monkeypatch.setenv("SUPERADMIN_RESET_PASSWORD", "1")
    out = io.StringIO()
    call_command("ensure_superadmin", stdout=out)
    assert User.objects.get(email="boss@example.com").check_password(new)
    assert new not in out.getvalue() and "boss@example.com" not in out.getvalue()
    assert list(LoginFailure.objects.values_list("key", flat=True)) == ["email:autre@example.com"]
    monkeypatch.setenv("SUPERADMIN_PASSWORD", "court")
    call_command("ensure_superadmin")  # mot de passe faible : refusé, rien ne change
    assert User.objects.get(email="boss@example.com").check_password(new)


def test_spa_fallback_serves_index(tmp_path, settings) -> None:  # type: ignore[no-untyped-def]
    (tmp_path / "index.html").write_text("<div id=root></div>", encoding="utf-8")
    settings.FRONTEND_DIST = tmp_path
    c = Client()
    r = c.get("/communautes/abc")
    assert r.status_code == 200 and b"root" in r.content and r["Cache-Control"] == "no-cache"
    assert c.get("/api/v1/nope/").status_code == 404  # l'API n'est jamais avalée par le frontend
    settings.FRONTEND_DIST = tmp_path / "absent"
    assert c.get("/parcours").status_code == 404
