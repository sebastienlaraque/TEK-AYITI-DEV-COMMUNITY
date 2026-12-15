from collections.abc import Callable

from django.http import HttpRequest, HttpResponse

# CSP des réponses d'API (JSON) : aucun script ni ressource externe attendus.
API_CSP = (
    "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
    "connect-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'"
)

# CSP de l'application React (page HTML). Monaco est servi par le site (compilé par Vite) ; seul Pyodide
# (CPython en WebAssembly, plusieurs dizaines de Mo) vient encore de jsdelivr, et seulement depuis le chemin de
# SA version figée : le reste de jsdelivr (n'importe quel paquet npm) n'est plus autorisé (audit M3).
# PYODIDE_CDN doit rester identique à PYODIDE_URL dans frontend/src/features/exercises/infrastructure/pyodide.worker.ts.
PYODIDE_CDN = "https://cdn.jsdelivr.net/pyodide/v0.27.7/full/"
SPA_CSP = (
    "default-src 'self'; base-uri 'self'; object-src 'none'; frame-ancestors 'none'; form-action 'self'; "
    "img-src 'self' data: blob:; font-src 'self' data:; style-src 'self' 'unsafe-inline'; "
    f"script-src 'self' 'wasm-unsafe-eval' blob: {PYODIDE_CDN}; worker-src 'self' blob:; "
    f"connect-src 'self' {PYODIDE_CDN}"
)


class SecurityHeadersMiddleware:
    """En-têtes de sécurité : Permissions-Policy partout, et une CSP adaptée à chaque type de réponse.

    - /api/v1/docs : Swagger UI (scripts et CDN propres) → pas de CSP imposée.
    - /api/… : réponses JSON → CSP stricte + Cache-Control no-store.
    - /django-admin/… : admin Django (styles/scripts internes) → pas de CSP imposée (protégé par X-Frame-Options).
    - reste (application React servie par spa_index, et ses ressources) → CSP autorisant Monaco/Pyodide.
    """

    def __init__(self, get_response: Callable[[HttpRequest], HttpResponse]) -> None:
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        response = self.get_response(request)
        response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        path = request.path
        if path.startswith("/api/v1/docs") or path.startswith("/django-admin/"):
            return response
        if path.startswith("/api/"):
            response.headers.setdefault("Cache-Control", "no-store")
            response.headers.setdefault("Content-Security-Policy", API_CSP)
        else:
            response.headers.setdefault("Content-Security-Policy", SPA_CSP)
        return response
