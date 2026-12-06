import pytest
from rest_framework.test import APIClient


class CsrfClient(APIClient):
    """Client qui se comporte comme le navigateur : récupère le cookie CSRF et renvoie l'en-tête."""

    def __init__(self) -> None:
        super().__init__(enforce_csrf_checks=True)
        self.get("/api/v1/auth/csrf/")

    def generic(self, method, path, data="", content_type="application/octet-stream", secure=False, **extra):  # type: ignore[no-untyped-def]
        token = self.cookies.get("csrftoken")
        if token is not None and method.upper() not in ("GET", "HEAD", "OPTIONS"):
            extra.setdefault("HTTP_X_CSRFTOKEN", token.value)
        return super().generic(method, path, data, content_type, secure, **extra)


@pytest.fixture
def client() -> CsrfClient:
    return CsrfClient()


@pytest.fixture
def make_client():  # type: ignore[no-untyped-def]
    return CsrfClient


@pytest.fixture
def login_as(make_client):  # type: ignore[no-untyped-def]
    """Client connecté avec un nouveau compte du rôle demandé : login_as("mentor") -> (client, user)."""
    from contexts.identity.tests.factories import PASSWORD, UserFactory

    def _login(role: str = "student", **extra):  # type: ignore[no-untyped-def]
        user = UserFactory(role=role, **extra)
        c = make_client()
        r = c.post("/api/v1/auth/login/", {"email": user.email, "password": PASSWORD}, format="json")
        assert r.status_code == 200, r.content
        return c, user

    return _login


@pytest.fixture
def published_exercise(login_as):  # type: ignore[no-untyped-def]
    """Exercice publié (avec un test) par un professeur : (client du professeur, professeur, id de l'exercice)."""
    mentor, user = login_as("mentor")
    r = mentor.post("/api/v1/manage/exercises/", {"title": "Calculer un total", "student_filename": "calc.py"}, format="json")
    ex_id = r.json()["id"]
    mentor.post(f"/api/v1/manage/exercises/{ex_id}/tests/", {"name": "Base", "content": "def test_a(): pass"}, format="json")
    assert mentor.post(f"/api/v1/manage/exercises/{ex_id}/status/", {"status": "published"}, format="json").status_code == 200
    return mentor, user, ex_id
