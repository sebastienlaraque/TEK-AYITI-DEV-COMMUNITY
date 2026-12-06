import pytest

pytestmark = [pytest.mark.django_db, pytest.mark.integration]

BODY = {"title": "Gestion de notes", "summary": "Application pour suivre ses notes.", "description": "Détails",
        "repo_url": "https://github.com/demo/notes", "tech": ["Python", "Django"]}


def test_project_lifecycle(login_as) -> None:  # type: ignore[no-untyped-def]
    owner, _ = login_as("student")
    r = owner.post("/api/v1/projects/", BODY, format="json")
    assert r.status_code == 201, r.json()
    pid = r.json()["id"]
    assert r.json()["status"] == "draft"
    viewer, _ = login_as("student")
    assert viewer.get(f"/api/v1/projects/{pid}/").status_code == 404  # brouillon invisible
    assert viewer.get("/api/v1/projects/").json()["count"] == 0
    assert owner.get("/api/v1/projects/?mine=1").json()["count"] == 1
    assert owner.post(f"/api/v1/projects/{pid}/publish/", {"published": True}, format="json").json()["status"] == "published"

    assert viewer.post(f"/api/v1/projects/{pid}/star/").json() == {"starred": True, "star_count": 1}
    assert viewer.get("/api/v1/projects/?tech=django").json()["results"][0]["starred"]
    fb = viewer.post(f"/api/v1/projects/{pid}/feedback/", {"body": "Très propre !"}, format="json")
    assert fb.status_code == 201
    detail = owner.get(f"/api/v1/projects/{pid}/").json()
    assert detail["feedback_count"] == 1 and detail["feedback"][0]["body"] == "Très propre !"
    assert owner.delete(f"/api/v1/projects/feedback/{fb.json()['id']}/").status_code == 403
    assert viewer.put(f"/api/v1/projects/{pid}/", BODY, format="json").status_code == 403
    bad = owner.put(f"/api/v1/projects/{pid}/", {**BODY, "demo_url": "javascript:alert(1)"}, format="json")
    assert bad.status_code == 400 and "demo_url" in bad.json()["error"]["details"]

    assert viewer.post(f"/api/v1/projects/{pid}/hide/", {"hidden": True}, format="json").status_code == 403
    mentor, _ = login_as("mentor")
    assert mentor.post(f"/api/v1/projects/{pid}/hide/", {"hidden": True}, format="json").json()["hidden"]
    assert viewer.get(f"/api/v1/projects/{pid}/").status_code == 404
    assert owner.delete(f"/api/v1/projects/{pid}/").status_code == 204
