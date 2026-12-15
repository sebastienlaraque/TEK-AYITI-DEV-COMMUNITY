"""Déploiement Render : un service web unique (API + frontend compilé) derrière le proxy HTTPS de Render.

Variables attendues (render.yaml) : DATABASE_URL, DJANGO_SECRET_KEY, EXECUTOR_API_KEY, RENDER_EXTERNAL_HOSTNAME
(fournie par Render), et facultativement DJANGO_ALLOWED_HOSTS / FRONTEND_ORIGIN pour un domaine personnalisé.
"""

import os

from .base import *  # noqa: F403
from .base import AUTH_COOKIES, DATABASES, enable_db_pool, env

DEBUG = False
# /django-admin/ fermé sur Internet (audit R7) ; DJANGO_ADMIN_ENABLED=1 le rouvre le temps d'une intervention.
DJANGO_ADMIN_ENABLED = env.bool("DJANGO_ADMIN_ENABLED", default=False)
_render_host = os.getenv("RENDER_EXTERNAL_HOSTNAME", "")
ALLOWED_HOSTS = [h for h in [_render_host, *env.list("DJANGO_ALLOWED_HOSTS", default=[])] if h]
FRONTEND_ORIGIN = env("FRONTEND_ORIGIN", default=f"https://{_render_host}" if _render_host else "")
CSRF_TRUSTED_ORIGINS = [f"https://{h}" for h in ALLOWED_HOSTS]

SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")  # TLS terminé par Render
# Client → Cloudflare → proxy Render → Django : REMOTE_ADDR est le proxy Render (le même pour tous les visiteurs).
# Cloudflare ajoute l'IP du client à X-Forwarded-For, puis Render ajoute celle de Cloudflare : l'IP réelle est
# l'avant-dernière entrée. Les entrées plus à gauche viennent du client et ne sont jamais crues (audit M1).
TRUSTED_PROXY_HOPS = env.int("TRUSTED_PROXY_HOPS", default=2)
SECURE_SSL_REDIRECT = True
SECURE_REDIRECT_EXEMPT = [r"^api/v1/health/$"]  # contrôle de santé interne de Render (HTTP)
AUTH_COOKIES["SECURE"] = True
CSRF_COOKIE_SECURE = True
SESSION_COOKIE_SECURE = True
SECURE_HSTS_SECONDS = 31_536_000

WHITENOISE_USE_FINDERS = False  # fichiers collectés au build (collectstatic)
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"},
}

# Service d'exécution lancé dans le même conteneur, sur la boucle locale uniquement (scripts/render-start.sh)
EXECUTOR_URL = env("EXECUTOR_URL", default="http://127.0.0.1:9101")
# Instance gratuite = 512 Mo pour Django + l'exécuteur + les exécutions simultanées (MAX_CONCURRENT_RUNS) :
# 128 Mo par exécution suffisent aux exercices et évitent qu'un pic de soumissions fasse tuer le conteneur.
EXECUTION_MEMORY_MB = env.int("EXECUTION_MEMORY_MB", default=128)
# Pool de connexions : 1 processus gunicorn × 8 fils → 8 connexions au plus (DB_POOL_MAX_SIZE=0 pour désactiver).
enable_db_pool(DATABASES["default"], env.int("DB_POOL_MAX_SIZE", default=8), env.int("DB_POOL_TIMEOUT", default=10))
