"""Réglages communs. Toute valeur sensible vient de l'environnement (backend/.env)."""

from datetime import timedelta
from pathlib import Path
from typing import Any

import environ

BASE_DIR = Path(__file__).resolve().parent.parent.parent
env = environ.Env()
environ.Env.read_env(BASE_DIR / ".env")

SECRET_KEY = env("DJANGO_SECRET_KEY")
DEBUG = env.bool("DJANGO_DEBUG", default=False)
ALLOWED_HOSTS = env.list("DJANGO_ALLOWED_HOSTS", default=["localhost", "127.0.0.1"])
FRONTEND_ORIGIN = env("FRONTEND_ORIGIN", default="http://localhost:5173")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "rest_framework_simplejwt.token_blacklist",
    "drf_spectacular",
    "shared.infrastructure.apps.SharedConfig",
    "contexts.identity.infrastructure.apps.IdentityConfig",
    "contexts.exercises.infrastructure.apps.ExercisesConfig",
    "contexts.learning.infrastructure.apps.LearningConfig",
    "contexts.community.infrastructure.apps.CommunityConfig",
    "contexts.projects.infrastructure.apps.ProjectsConfig",
    "contexts.admin_content.infrastructure.apps.AdminContentConfig",
    "contexts.live.infrastructure.apps.LiveConfig",
]

# Temps réel (live coding) : Channels sur ASGI. Couche en mémoire = un seul processus web (WEB_CONCURRENCY=1) ;
# au-delà, il faudra une couche partagée (Render Key Value + channels-redis) et un stockage partagé des salles.
ASGI_APPLICATION = "config.asgi.application"
CHANNEL_LAYERS = {"default": {"BACKEND": "channels.layers.InMemoryChannelLayer"}}

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "shared.interface.middleware.AsyncFileResponseMiddleware",  # fichiers servis en async sous ASGI (audit P5)
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",  # admin Django uniquement (cookie limité à /django-admin/)
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "shared.interface.middleware.SecurityHeadersMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
TEMPLATES = [  # admin Django et documentation de l'API (Swagger UI)
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates", "DIRS": [], "APP_DIRS": True,
        "OPTIONS": {"context_processors": [
            "django.template.context_processors.request",
            "django.contrib.auth.context_processors.auth",
            "django.contrib.messages.context_processors.messages",
        ]},
    },
]

# --- Admin Django (super administrateurs) : /django-admin/, fichiers statiques servis par WhiteNoise
# Exposé seulement si DJANGO_ADMIN_ENABLED (vrai par défaut en développement, faux sur Render : audit R7).
DJANGO_ADMIN_ENABLED = env.bool("DJANGO_ADMIN_ENABLED", default=True)
STATIC_URL = "/django-static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
WHITENOISE_USE_FINDERS = True  # pas besoin de collectstatic en local
# Frontend compilé (frontend/dist) : servi par Django à la même adresse que l'API quand il existe (déploiement Render)
FRONTEND_DIST = BASE_DIR.parent / "frontend" / "dist"
if (FRONTEND_DIST / "index.html").exists():
    WHITENOISE_ROOT = FRONTEND_DIST
# Fichiers à nom haché (Vite : /assets/nom-HASH8.ext ; collectstatic : nom.HASH12.ext) : mis en cache un an par le
# navigateur. index.html garde la durée courte par défaut (60 s) pour que chaque déploiement soit vu tout de suite.
WHITENOISE_IMMUTABLE_FILE_TEST = r"^/assets/.+-[A-Za-z0-9_-]{8}\.\w+$|\.[0-9a-f]{12}\.\w+$"
SESSION_COOKIE_NAME = "tek_admin_session"
SESSION_COOKIE_PATH = "/django-admin/"
SESSION_COOKIE_AGE = 8 * 3600
SESSION_COOKIE_SAMESITE = "Lax"
AUTHENTICATION_BACKENDS = ["contexts.identity.infrastructure.admin_auth.ThrottledSuperuserBackend"]
AUTH_PASSWORD_VALIDATORS = [{"NAME": "contexts.identity.infrastructure.admin_auth.PasswordPolicyValidator"}]

# Hébergé (Render…) : DATABASE_URL ; en local : DB_NAME / DB_USER / DB_PASSWORD (backend/.env)
if env("DATABASE_URL", default=""):
    DATABASES = {"default": env.db("DATABASE_URL")}
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": env("DB_NAME"),
            "USER": env("DB_USER"),
            "PASSWORD": env("DB_PASSWORD"),
            "HOST": env("DB_HOST", default="localhost"),
            "PORT": env.int("DB_PORT", default=5432),
        }
    }
DATABASES["default"].update({"CONN_MAX_AGE": 60, "ATOMIC_REQUESTS": False})  # transactions explicites via UnitOfWork


def enable_db_pool(database: dict[str, Any], max_size: int, timeout: int) -> None:
    """Pool de connexions psycopg (Django ≥ 5.1) : au plus max_size connexions par processus.

    Au-delà, une requête attend une connexion libre au plus `timeout` secondes puis échoue proprement (503)
    au lieu d'ouvrir une connexion de plus : la base (100 connexions sur l'offre Render 256 Mo) n'est jamais
    saturée par un pic de trafic. max_size=0 désactive le pool (connexions persistantes classiques).
    """
    if max_size <= 0:
        return
    database["CONN_MAX_AGE"] = 0  # obligatoire avec le pool
    database["CONN_HEALTH_CHECKS"] = True  # connexion coupée par la base → remplacée sans erreur
    database.setdefault("OPTIONS", {})["pool"] = {
        "min_size": 1,
        "max_size": max_size,
        "timeout": timeout,
        "max_idle": 300,
    }
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
AUTH_USER_MODEL = "identity.User"

PASSWORD_HASHERS = [
    # Argon2 borné (19 Mio, 2 calculs à la fois au plus) : voir contexts/identity/infrastructure/hashers.py
    "contexts.identity.infrastructure.hashers.BoundedArgon2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2PasswordHasher",
]

LANGUAGE_CODE = "fr"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True

# --- API
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": ["shared.interface.authentication.CookieJWTAuthentication"],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_PARSER_CLASSES": ["rest_framework.parsers.JSONParser"],
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "EXCEPTION_HANDLER": "shared.interface.exceptions.api_exception_handler",
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.LimitOffsetPagination",
    "PAGE_SIZE": 20,
    "UNAUTHENTICATED_USER": None,
    "DEFAULT_THROTTLE_CLASSES": ["shared.interface.throttles.ApiUserThrottle"],
}
# Cache partagé dans PostgreSQL : les limites de débit (DRF) valent pour tous les processus et toutes les
# instances, pas seulement pour le processus qui a reçu la requête. Table créée par la migration shared 0004.
CACHES = {"default": {"BACKEND": "django.core.cache.backends.db.DatabaseCache", "LOCATION": "django_cache"}}
# Limites de débit (audit R3, R5). Une école peut partager une seule IP : rester large par IP.
THROTTLE_RATES = {
    "api": env("THROTTLE_API", default="3000/hour"),
    "signup": env("THROTTLE_SIGNUP", default="30/hour"),
    "submit": env("THROTTLE_SUBMIT", default="60/hour"),
    "password": env("THROTTLE_PASSWORD", default="10/hour"),
}
SPECTACULAR_SETTINGS = {
    "TITLE": "TEK-AYITI DevCommunity API",
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
    # Schéma et Swagger UI réservés aux administrateurs connectés (audit F2) : pas de carte publique de l'API.
    "SERVE_PERMISSIONS": ["shared.interface.permissions.IsAdmin"],
}

SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=15),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=7),
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
    "UPDATE_LAST_LOGIN": False,
    "USER_ID_FIELD": "id",
    "USER_ID_CLAIM": "user_id",
    "SIGNING_KEY": SECRET_KEY,
}
AUTH_COOKIES = {
    "ACCESS": "tek_access",
    "REFRESH": "tek_refresh",
    "SECURE": not DEBUG,
    "SAMESITE": "Lax",
    "REFRESH_PATH": "/api/v1/auth/",
}

# --- Sécurité
DATA_UPLOAD_MAX_MEMORY_SIZE = 16 * 1024 * 1024  # import d'un dossier d'exercices (.zip en base64)
CSRF_COOKIE_NAME = "csrftoken"
CSRF_COOKIE_HTTPONLY = False  # lu par le frontend pour l'en-tête X-CSRFToken (double soumission)
CSRF_COOKIE_SAMESITE = "Lax"
CSRF_TRUSTED_ORIGINS = [FRONTEND_ORIGIN]
SESSION_COOKIE_HTTPONLY = True
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = "DENY"
SECURE_REFERRER_POLICY = "same-origin"

# Service d'exécution séparé (executor/) : Django n'exécute jamais de code étudiant
EXECUTOR_URL = env("EXECUTOR_URL", default="http://127.0.0.1:9101")
EXECUTOR_API_KEY = env("EXECUTOR_API_KEY", default="")
# Mémoire maximale d'une exécution de code étudiant (Mo). Render gratuit (512 Mo au total) : voir render.py.
EXECUTION_MEMORY_MB = env.int("EXECUTION_MEMORY_MB", default=256)

# Génération des métadonnées d'exercice par IA (facultative ; sans ANTHROPIC_API_KEY : analyse statique des tests)
AI_METADATA_ENABLED = env.bool("AI_METADATA_ENABLED", default=True)
AI_METADATA_MODEL = env("AI_METADATA_MODEL", default="claude-opus-5-5")
AI_METADATA_EFFORT = env("AI_METADATA_EFFORT", default="low")  # tâche simple : effort minimal
AI_METADATA_MAX_TOKENS = env.int("AI_METADATA_MAX_TOKENS", default=4000)

# email : essais par compte depuis une même IP ; account : par compte, toutes IP confondues ; ip : par IP.
LOGIN_THROTTLE = {"email": 5, "account": 50, "ip": 30, "window_minutes": 15, "lock_minutes": 15}
# Nombre de proxys de confiance devant Django qui AJOUTENT une entrée à X-Forwarded-For (0 = REMOTE_ADDR seul).
# Render : client → Cloudflare → proxy Render → Django, voir config/settings/render.py.
TRUSTED_PROXY_HOPS = env.int("TRUSTED_PROXY_HOPS", default=0)
DEMO_PASSWORD = env("DEMO_PASSWORD", default="")

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["console"], "level": "INFO"},
}
