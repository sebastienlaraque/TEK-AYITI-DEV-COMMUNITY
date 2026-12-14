from collections.abc import Callable

from django.http import HttpRequest, HttpResponse

# CSP des réponses d'API (JSON) : aucun script ni ressource externe attendus.
API_CSP = (
    "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
    "connect-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'"
)

# CSP de l'application React (page HTML) : autorise l'éditeur Monaco et Pyodide (WebAssembly)
# chargés depuis cdn.jsdelivr.net et leurs workers (blob:), l'API en même origine, et les styles en ligne
# injectés par Tailwind et Monaco. La feuille de style et la police de Monaco viennent aussi du CDN : sans
# style-src/font-src jsdelivr, l'éditeur s'affiche cassé et ne peut plus être modifié à la souris.
SPA_CSP = (
    "default-src 'self'; base-uri 'self'; object-src 'none'; frame-ancestors 'none'; form-action 'self'; "
    "img-src 'self' data: blob:; font-src 'self' data: https://cdn.jsdelivr.net; "
    "style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
    "script-src 'self' 'wasm-unsafe-eval' blob: https://cdn.jsdelivr.net; worker-src 'self' blob:; "
    "connect-src 'self' https://cdn.jsdelivr.net"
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
