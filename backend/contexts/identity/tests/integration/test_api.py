import re

import pytest
from django.core import mail
from django.test import override_settings
from rest_framework.test import APIClient

from contexts.identity.infrastructure.models import EmailOtp, LoginFailure, User
from contexts.identity.tests.factories import PASSWORD, UserFactory

pytestmark = [pytest.mark.django_db, pytest.mark.integration]


def login(client, email: str, password: str = PASSWORD):  # type: ignore[no-untyped-def]
    return client.post("/api/v1/auth/login/", {"email": email, "password": password}, format="json")


def test_health(client) -> None:  # type: ignore[no-untyped-def]
    r = client.get("/api/v1/health/")
    assert r.status_code == 200 and r.json() == {"status": "ok"}
    assert r["Cache-Control"] == "no-store"


def test_api_schema_is_reserved_to_admins(make_client) -> None:  # type: ignore[no-untyped-def]
    """Audit F2 : ni un visiteur ni un étudiant ne lisent la liste des routes."""
    assert make_client().get("/api/v1/schema/").status_code in (401, 403)
    UserFactory(email="s@example.com")
    UserFactory(role="admin", email="root@example.com")
    student, admin = make_client(), make_client()
    login(student, "s@example.com")
    login(admin, "root@example.com")
    assert student.get("/api/v1/schema/").status_code == 403
    assert admin.get("/api/v1/schema/").status_code == 200


def code_in(message) -> str:  # type: ignore[no-untyped-def]
    return re.search(r"\b(\d{6})\b", message.body).group(1)  # type: ignore[union-attr]


def test_register_emails_a_code_then_verification_opens_the_session(client) -> None:  # type: ignore[no-untyped-def]
    r = client.post("/api/v1/auth/register/",
                    {"email": "New@Example.com", "full_name": "Jean Baptiste", "password": PASSWORD}, format="json")
    assert r.status_code == 201, r.json()
    assert r.json() == {"email": "new@example.com", "verification_required": True, "code_sent": True}
    assert "tek_access" not in r.cookies and client.get("/api/v1/me/").status_code in (401, 403)
    assert len(mail.outbox) == 1 and mail.outbox[0].to == ["new@example.com"]
    code = code_in(mail.outbox[0])
    assert code in mail.outbox[0].subject
    row = User.objects.get(email="new@example.com")
    assert row.email_verified_at is None and row.password.startswith(("md5$", "argon2"))
    assert code not in str(list(EmailOtp.objects.values_list("code_hash", flat=True)))  # seule l'empreinte est stockée

    r = login(client, "new@example.com")
    assert r.status_code == 403 and r.json()["error"]["code"] == "email_not_verified"
    assert len(mail.outbox) == 1  # moins d'une minute après l'inscription : pas de nouveau code

    r = client.post("/api/v1/auth/verify-email/", {"email": "new@example.com", "code": "000000"}, format="json")
    assert r.status_code == 400 and r.json()["error"]["code"] == "invalid_otp"
    r = client.post("/api/v1/auth/verify-email/", {"email": "new@example.com", "code": code}, format="json")
    assert r.status_code == 200 and r.json()["email"] == "new@example.com"
    assert r.cookies["tek_access"]["httponly"] and r.cookies["tek_refresh"]["httponly"]
    assert client.get("/api/v1/me/").json()["full_name"] == "Jean Baptiste"
    assert login(client, "new@example.com").status_code == 200
    r = client.post("/api/v1/auth/verify-email/", {"email": "new@example.com", "code": code}, format="json")
    assert r.status_code == 400  # code à usage unique, pas de session sans code


def test_resend_code_never_reveals_accounts(client) -> None:  # type: ignore[no-untyped-def]
    UserFactory(email="known@example.com")  # compte déjà vérifié
    for email in ("known@example.com", "ghost@example.com", "pas-un-email"):
        assert client.post("/api/v1/auth/verify-email/resend/", {"email": email}, format="json").status_code == 202
    assert mail.outbox == []


def test_register_errors_use_central_format(client) -> None:  # type: ignore[no-untyped-def]
    UserFactory(email="dup@example.com")
    r = client.post("/api/v1/auth/register/", {"email": "dup@example.com", "full_name": "Jean B", "password": PASSWORD},
                    format="json")
    fresh = client.post("/api/v1/auth/register/", {"email": "libre@example.com", "full_name": "Jean B",
                                                   "password": PASSWORD}, format="json")
    # Audit R4 : même statut et mêmes champs, que l'adresse soit prise ou non.
    assert r.status_code == fresh.status_code == 201 and r.json().keys() == fresh.json().keys()
    assert r.json()["verification_required"] is True and "tek_access" not in r.cookies
    assert [m.to for m in mail.outbox] == [["dup@example.com"], ["libre@example.com"]]
    assert "existe déjà" in mail.outbox[0].body and User.objects.filter(email__iexact="dup@example.com").count() == 1
    r = client.post("/api/v1/auth/register/", {"email": "x@example.com", "full_name": "Jean B", "password": "court"},
                    format="json")
    assert r.status_code == 400 and r.json()["error"]["code"] == "weak_password"
    r = client.post("/api/v1/auth/register/", {"email": "x@example.com"}, format="json")
    assert r.status_code == 400 and r.json()["error"]["code"] == "validation_error"


def test_post_without_csrf_token_is_rejected() -> None:
    raw = APIClient(enforce_csrf_checks=True)
    r = raw.post("/api/v1/auth/login/", {"email": "a@example.com", "password": PASSWORD}, format="json")
    assert r.status_code == 403


def test_authenticated_write_requires_csrf(client) -> None:  # type: ignore[no-untyped-def]
    u = UserFactory()
    assert login(client, u.email).status_code == 200
    r = client.patch("/api/v1/me/", {"bio": "Salut"}, format="json", HTTP_X_CSRFTOKEN="forged")
    assert r.status_code == 403
    assert client.patch("/api/v1/me/", {"bio": "Salut"}, format="json").json()["bio"] == "Salut"


def test_login_failure_lockout(client, settings) -> None:  # type: ignore[no-untyped-def]
    settings.LOGIN_THROTTLE = {**settings.LOGIN_THROTTLE, "email": 3}
    u = UserFactory()
    for _ in range(3):
        assert login(client, u.email, "mauvais-mot-de-passe").status_code == 400
    r = login(client, u.email)
    assert r.status_code == 429 and r.json()["error"]["details"]["retry_after"] > 0
    assert LoginFailure.objects.filter(key=f"email:{u.email}").exists()


def test_unauthenticated_access_is_401(client) -> None:  # type: ignore[no-untyped-def]
    assert client.get("/api/v1/me/").status_code == 401


def test_refresh_rotates_and_logout_revokes(client) -> None:  # type: ignore[no-untyped-def]
    u = UserFactory()
    login(client, u.email)
    old_refresh = client.cookies["tek_refresh"].value
    r = client.post("/api/v1/auth/refresh/")
    assert r.status_code == 204 and client.cookies["tek_refresh"].value != old_refresh
    client.post("/api/v1/auth/logout/")
    assert client.get("/api/v1/me/").status_code == 401
    replay = APIClient(enforce_csrf_checks=False)
    replay.cookies["tek_refresh"] = old_refresh
    assert replay.post("/api/v1/auth/refresh/").status_code in (401, 403)


def test_disabling_user_revokes_refresh(make_client) -> None:  # type: ignore[no-untyped-def]
    admin, victim = UserFactory(role="admin"), UserFactory()
    victim_client, admin_client = make_client(), make_client()
    login(victim_client, victim.email)
    login(admin_client, admin.email)
    r = admin_client.post(f"/api/v1/users/{victim.id}/status/", {"status": "disabled"}, format="json")
    assert r.status_code == 200 and r.json()["status"] == "disabled"
    assert victim_client.get("/api/v1/me/").status_code == 401  # access refusé : compte inactif
    assert victim_client.post("/api/v1/auth/refresh/").status_code == 401


def test_admin_endpoints_are_forbidden_to_students(client) -> None:  # type: ignore[no-untyped-def]
    u = UserFactory()
    login(client, u.email)
    assert client.get("/api/v1/users/").status_code == 403
    assert client.post(f"/api/v1/users/{u.id}/role/", {"role": "admin"}, format="json").status_code == 403


def test_admin_lists_and_last_admin_guard(client) -> None:  # type: ignore[no-untyped-def]
    admin = UserFactory(role="admin")
    UserFactory.create_batch(3)
    login(client, admin.email)
    r = client.get("/api/v1/users/?role=student&limit=2")
    assert r.status_code == 200 and r.json()["count"] == 3 and len(r.json()["results"]) == 2
    r = client.post(f"/api/v1/users/{admin.id}/role/", {"role": "student"}, format="json")
    assert r.status_code == 409 and r.json()["error"]["code"] == "last_admin"


def test_password_reset_flow(client) -> None:  # type: ignore[no-untyped-def]
    u = UserFactory()
    assert client.post("/api/v1/auth/password-reset/", {"email": u.email}, format="json").status_code == 202
    assert client.post("/api/v1/auth/password-reset/", {"email": "ghost@example.com"}, format="json").status_code == 202
    assert len(mail.outbox) == 1
    code = code_in(mail.outbox[0])
    r = client.post("/api/v1/auth/password-reset/confirm/",
                    {"email": u.email, "code": "000000", "new_password": "Brand-New-Pass-77"}, format="json")
    assert r.status_code == 400 and r.json()["error"]["code"] == "invalid_otp"
    r = client.post("/api/v1/auth/password-reset/confirm/",
                    {"email": u.email, "code": code, "new_password": "Brand-New-Pass-77"}, format="json")
    assert r.status_code == 204
    assert login(client, u.email, "Brand-New-Pass-77").status_code == 200
    r = client.post("/api/v1/auth/password-reset/confirm/",
                    {"email": u.email, "code": code, "new_password": "Other-New-Pass-88"}, format="json")
    assert r.status_code == 400  # code à usage unique


def test_change_password(client) -> None:  # type: ignore[no-untyped-def]
    u = UserFactory()
    login(client, u.email)
    r = client.post("/api/v1/me/password/", {"current_password": PASSWORD, "new_password": "Brand-New-Pass-77"},
                    format="json")
    assert r.status_code == 204
    assert client.get("/api/v1/me/").status_code == 200  # nouvelle session émise


def test_password_change_closes_other_sessions_immediately(make_client) -> None:  # type: ignore[no-untyped-def]
    """Audit F3 : un access token volé ne survit pas 15 minutes au changement de mot de passe."""
    u = UserFactory()
    me, thief = make_client(), make_client()
    login(me, u.email)
    login(thief, u.email)
    assert thief.get("/api/v1/me/").status_code == 200
    r = me.post("/api/v1/me/password/", {"current_password": PASSWORD, "new_password": "Brand-New-Pass-77"},
                format="json")
    assert r.status_code == 204
    assert thief.get("/api/v1/me/").status_code == 401
    assert me.get("/api/v1/me/").status_code == 200


def test_admin_soft_deletes_users(make_client) -> None:  # type: ignore[no-untyped-def]
    admin_user = UserFactory(role="admin", email="root@example.com")
    target = UserFactory(email="gone@example.com")
    admin = make_client()
    login(admin, "root@example.com")
    student = make_client()
    login(student, "gone@example.com")
    assert student.delete(f"/api/v1/users/{admin_user.id}/").status_code == 403
    assert admin.delete(f"/api/v1/users/{admin_user.id}/").status_code == 400  # pas soi-même
    assert admin.delete(f"/api/v1/users/{target.id}/").status_code == 204
    target.refresh_from_db()
    assert target.deleted_at and target.status == "disabled" and target.email.endswith(".invalid")
    assert not target.has_usable_password()
    assert all(u["id"] != str(target.id) for u in admin.get("/api/v1/users/").json()["results"])
    assert student.get("/api/v1/me/").status_code in (401, 403)  # session révoquée / compte inactif
    assert login(make_client(), "gone@example.com").status_code == 400
    # l'adresse peut resservir
    assert make_client().post("/api/v1/auth/register/", {"email": "gone@example.com", "full_name": "Nouveau Compte",
                                                         "password": PASSWORD}, format="json").status_code == 201


@override_settings(EMAIL_VERIFICATION=False, PASSWORD_SELF_RESET=False)
def test_without_email_registration_opens_a_session_and_self_reset_is_closed(client) -> None:  # type: ignore[no-untyped-def]
    r = client.post("/api/v1/auth/register/",
                    {"email": "solo@example.com", "full_name": "Jean Baptiste", "password": PASSWORD}, format="json")
    assert r.status_code == 201 and r.json()["verification_required"] is False and r.json()["email"] == "solo@example.com"
    assert r.cookies["tek_access"]["httponly"] and mail.outbox == []
    assert client.get("/api/v1/auth/options/").json() == {"self_password_reset": False}
    for path, body in (("/api/v1/auth/password-reset/", {"email": "solo@example.com"}),
                       ("/api/v1/auth/password-reset/confirm/",
                        {"email": "solo@example.com", "code": "123456", "new_password": "Brand-New-Pass-77"})):
        r = client.post(path, body, format="json")
        assert r.status_code == 403 and r.json()["error"]["code"] == "self_reset_disabled"
    assert mail.outbox == []


def test_admin_resets_a_password(make_client) -> None:  # type: ignore[no-untyped-def]
    UserFactory(role="admin", email="root@example.com")
    target = UserFactory(email="lost@example.com")
    other = UserFactory(email="other@example.com")
    student, admin = make_client(), make_client()
    assert login(student, "lost@example.com").status_code == 200
    login(admin, "root@example.com")
    outsider = make_client()
    login(outsider, "other@example.com")
    assert outsider.post(f"/api/v1/users/{target.id}/password-reset/").status_code == 403  # pas un administrateur

    r = admin.post(f"/api/v1/users/{target.id}/password-reset/")
    assert r.status_code == 200 and r["Cache-Control"] == "no-store"
    temp = r.json()["temporary_password"]
    assert len(temp) == 19 and temp.count("-") == 3
    assert student.post("/api/v1/auth/refresh/").status_code in (400, 401, 403)  # sessions fermées (non renouvelables)
    assert student.get("/api/v1/me/").status_code == 401  # audit F3 : l'access token encore valide est refusé
    assert login(make_client(), "lost@example.com").status_code == 400  # ancien mot de passe refusé
    assert login(make_client(), "lost@example.com", temp).status_code == 200
    entry = admin.get("/api/v1/admin/audit/?action=user.password_reset").json()["results"][0]
    assert entry["target_id"] == str(target.id) and "lost@example.com" not in str(entry) and temp not in str(entry)

    me = User.objects.get(email="root@example.com")
    r = admin.post(f"/api/v1/users/{me.id}/password-reset/")
    assert r.status_code == 400  # jamais pour soi-même
    other.refresh_from_db()
    assert login(make_client(), "other@example.com").status_code == 200  # autres comptes intacts


def test_last_admin_check_locks_the_admin_rows() -> None:
    """Deux administrateurs qui se rétrogradent en même temps : le décompte verrouille les lignes (FOR UPDATE),
    le second attend le premier et voit qu'il ne reste qu'un administrateur."""
    from django.db import connection, transaction
    from django.test.utils import CaptureQueriesContext

    from contexts.identity.domain.model import Role
    from contexts.identity.infrastructure.repositories import DjangoUserRepository

    UserFactory(role="admin")
    with transaction.atomic(), CaptureQueriesContext(connection) as ctx:
        assert DjangoUserRepository().count_active_with_role(Role.ADMIN) == 1
    assert "FOR UPDATE" in ctx.captured_queries[-1]["sql"]
