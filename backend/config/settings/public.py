"""Exposition publique temporaire via un tunnel Cloudflare (https://*.trycloudflare.com).

Le serveur n'écoute qu'en local (127.0.0.1) : seul le tunnel y accède.
"""

from .base import *  # noqa: F403
from .base import AUTH_COOKIES, CSRF_TRUSTED_ORIGINS

DEBUG = False
ALLOWED_HOSTS = ["localhost", "127.0.0.1", ".trycloudflare.com"]
CSRF_TRUSTED_ORIGINS = [*CSRF_TRUSTED_ORIGINS, "https://*.trycloudflare.com"]
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")  # TLS terminé par Cloudflare
AUTH_COOKIES["SECURE"] = True
CSRF_COOKIE_SECURE = True
SESSION_COOKIE_SECURE = True
SECURE_HSTS_SECONDS = 3600  # court : l'adresse trycloudflare change à chaque lancement
