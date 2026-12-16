"""Point d'entrée ASGI : HTTP (Django) + WebSocket (Channels) dans le même processus.

Production : gunicorn -k uvicorn_worker.UvicornWorker config.asgi:application (scripts/render-start.sh).
"""

import os

from django.core.asgi import get_asgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.prod")
django_http = get_asgi_application()  # avant tout import de code Django (modèles)

from channels.routing import ProtocolTypeRouter, URLRouter  # noqa: E402
from channels.security.websocket import AllowedHostsOriginValidator  # noqa: E402

from contexts.live.interface.routing import websocket_urlpatterns  # noqa: E402
from shared.interface.ws_auth import CookieJWTWebSocketMiddleware  # noqa: E402

application = ProtocolTypeRouter({
    "http": django_http,
    # Origin vérifiée (ALLOWED_HOSTS) : un autre site ne peut pas ouvrir le WebSocket avec les cookies de l'élève.
    "websocket": AllowedHostsOriginValidator(CookieJWTWebSocketMiddleware(URLRouter(websocket_urlpatterns))),
})
