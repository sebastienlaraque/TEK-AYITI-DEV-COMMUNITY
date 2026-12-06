"""Sert l'application React (frontend/dist/index.html) pour toute route qui n'est ni l'API ni l'admin Django."""

from pathlib import Path

from django.conf import settings
from django.http import HttpRequest, HttpResponse, HttpResponseNotFound


def spa_index(request: HttpRequest) -> HttpResponse:
    index = Path(settings.FRONTEND_DIST) / "index.html"
    if not index.exists():
        return HttpResponseNotFound("Frontend non compilé (npm run build).")
    response = HttpResponse(index.read_bytes(), content_type="text/html; charset=utf-8")
    response["Cache-Control"] = "no-cache"  # les fichiers JS/CSS ont un nom versionné, l'index doit être relu
    return response
