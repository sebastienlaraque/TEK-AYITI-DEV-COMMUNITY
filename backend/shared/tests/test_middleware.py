"""En-têtes de sécurité par type de réponse (sans base de données)."""

from pathlib import Path

from django.http import HttpResponse
from django.test import RequestFactory

from shared.interface.middleware import API_CSP, PYODIDE_CDN, SPA_CSP, SecurityHeadersMiddleware

rf = RequestFactory()


def _apply(path: str) -> HttpResponse:
    middleware = SecurityHeadersMiddleware(lambda _req: HttpResponse("ok"))
    return middleware(rf.get(path))


def test_spa_page_gets_csp_allowing_pyodide_only() -> None:
    response = _apply("/connexion")
    csp = response.headers["Content-Security-Policy"]
    assert csp == SPA_CSP
    assert "wasm-unsafe-eval" in csp
    # Audit M3 : plus aucune autorisation sur tout jsdelivr, seulement le chemin de la version de Pyodide.
    assert "https://cdn.jsdelivr.net " not in csp + " " and "https://cdn.jsdelivr.net;" not in csp
    assert f"script-src 'self' 'wasm-unsafe-eval' blob: {PYODIDE_CDN};" in csp
    assert response.headers["Permissions-Policy"]


def test_csp_pyodide_path_matches_the_worker() -> None:
    worker = Path(__file__).resolve().parents[3] / "frontend/src/features/exercises/infrastructure/pyodide.worker.ts"
    if worker.exists():  # dépôt complet : la CSP doit suivre la version chargée par le worker
        assert f"'{PYODIDE_CDN}'" in worker.read_text(encoding="utf-8")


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


def test_django_admin_is_closed_unless_enabled(client, settings) -> None:  # type: ignore[no-untyped-def]
    """Audit R7 : /django-admin/ n'existe pas en production (DJANGO_ADMIN_ENABLED faux)."""
    import importlib

    from django.urls import clear_url_caches

    import config.urls

    try:
        for enabled, expected in ((False, 404), (True, 302)):
            settings.DJANGO_ADMIN_ENABLED = enabled
            importlib.reload(config.urls)
            clear_url_caches()
            assert client.get("/django-admin/").status_code == expected
    finally:
        settings.DJANGO_ADMIN_ENABLED = True
        importlib.reload(config.urls)
        clear_url_caches()
