"""En-têtes de sécurité par type de réponse (sans base de données)."""

from django.http import HttpResponse
from django.test import RequestFactory

from shared.interface.middleware import API_CSP, SPA_CSP, SecurityHeadersMiddleware

rf = RequestFactory()


def _apply(path: str) -> HttpResponse:
    middleware = SecurityHeadersMiddleware(lambda _req: HttpResponse("ok"))
    return middleware(rf.get(path))


def test_spa_page_gets_csp_allowing_monaco_and_pyodide() -> None:
    response = _apply("/connexion")
    csp = response.headers["Content-Security-Policy"]
    assert csp == SPA_CSP
    assert "https://cdn.jsdelivr.net" in csp
    assert "wasm-unsafe-eval" in csp
    # Feuille de style et police de Monaco : sans elles, l'éditeur s'affiche cassé.
    assert "style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net" in csp
    assert "font-src 'self' data: https://cdn.jsdelivr.net" in csp
    assert response.headers["Permissions-Policy"]


def test_api_response_gets_strict_csp_and_no_store() -> None:
    response = _apply("/api/v1/exercises/")
    assert response.headers["Content-Security-Policy"] == API_CSP
    assert response.headers["Cache-Control"] == "no-store"


def test_swagger_docs_keep_no_imposed_csp() -> None:
    assert "Content-Security-Policy" not in _apply("/api/v1/docs/").headers


def test_django_admin_keeps_no_imposed_csp() -> None:
    response = _apply("/django-admin/login/")
    assert "Content-Security-Policy" not in response.headers
    assert response.headers["Permissions-Policy"]
