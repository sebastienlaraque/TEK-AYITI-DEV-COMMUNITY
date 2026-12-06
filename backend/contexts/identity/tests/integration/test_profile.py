import base64
import io

import pytest
from PIL import Image

from contexts.identity.infrastructure.models import User

pytestmark = [pytest.mark.django_db, pytest.mark.integration]


def png_data_url(w: int = 400, h: int = 300) -> str:
    buf = io.BytesIO()
    Image.new("RGB", (w, h), (37, 99, 235)).save(buf, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()


def test_avatar_upload_reencoded_and_served(login_as) -> None:  # type: ignore[no-untyped-def]
    c, user = login_as("student")
    r = c.put("/api/v1/me/avatar/", {"image": png_data_url()}, format="json")
    assert r.status_code == 200 and r.json()["avatar_version"] == 1
    img = c.get(f"/api/v1/users/{user.id}/avatar/")
    assert img.status_code == 200 and img["Content-Type"] == "image/webp"
    assert "max-age" in img["Cache-Control"]
    with Image.open(io.BytesIO(img.content)) as out:
        assert out.size == (256, 256)
    assert c.get("/api/v1/me/").json()["avatar_version"] == 1
    assert c.delete("/api/v1/me/avatar/").status_code == 204
    assert c.get(f"/api/v1/users/{user.id}/avatar/").status_code == 404


NOT_IMAGE = "data:text/plain;base64," + base64.b64encode(b"hello").decode()


@pytest.mark.parametrize("payload", ["data:image/png;base64,!!!", NOT_IMAGE])
def test_avatar_rejects_invalid_images(login_as, payload: str) -> None:  # type: ignore[no-untyped-def]
    c, _ = login_as("student")
    r = c.put("/api/v1/me/avatar/", {"image": payload}, format="json")
    assert r.status_code == 400 and r.json()["error"]["code"] == "validation_error"


def test_public_profile_and_group(login_as) -> None:  # type: ignore[no-untyped-def]
    c, user = login_as("student", full_name="Élise Profil")
    assert c.patch("/api/v1/me/", {"group_name": "  L1   Info "}, format="json").json()["group_name"] == "L1 Info"
    other, _ = login_as("student")
    p = other.get(f"/api/v1/users/{user.id}/profile/").json()
    assert p["full_name"] == "Élise Profil" and p["group_name"] == "L1 Info" and "email" not in p
    assert p["stats"]["exercises_done"] == 0
    User.objects.filter(pk=user.pk).update(status="disabled")
    assert other.get(f"/api/v1/users/{user.id}/profile/").status_code == 404


def test_activity_is_tracked(login_as) -> None:  # type: ignore[no-untyped-def]
    c, user = login_as("student")
    c.get("/api/v1/me/")
    user.refresh_from_db()
    assert user.last_activity_at is not None
