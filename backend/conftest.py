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
