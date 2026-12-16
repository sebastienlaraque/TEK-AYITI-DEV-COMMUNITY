"""Audit P6 : un administrateur ordinaire ne peut pas prendre la main sur le super administrateur."""

import pytest

from contexts.identity.tests.factories import UserFactory

pytestmark = pytest.mark.django_db


def test_admin_cannot_touch_the_superadmin(login_as) -> None:  # type: ignore[no-untyped-def]
    admin, _ = login_as("admin")
    root = UserFactory(role="admin", is_superuser=True)
    base = f"/api/v1/users/{root.id}"
    assert admin.post(f"{base}/password-reset/").status_code == 403
    assert admin.post(f"{base}/role/", {"role": "student"}, format="json").status_code == 403
    assert admin.post(f"{base}/status/", {"status": "disabled"}, format="json").status_code == 403
    assert admin.delete(f"{base}/").status_code == 403
    root.refresh_from_db()
    assert root.role == "admin" and root.status == "active" and root.is_superuser and root.deleted_at is None


def test_superadmin_still_administers_everyone(login_as) -> None:  # type: ignore[no-untyped-def]
    root, _ = login_as("admin", is_superuser=True)
    other_root = UserFactory(role="admin", is_superuser=True)
    admin = UserFactory(role="admin")
    r = root.post(f"/api/v1/users/{other_root.id}/password-reset/")
    assert r.status_code == 200 and r.json()["temporary_password"]
    assert root.post(f"/api/v1/users/{admin.id}/role/", {"role": "mentor"}, format="json").status_code == 200
