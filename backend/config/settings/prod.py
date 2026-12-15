from .base import *  # noqa: F403
from .base import AUTH_COOKIES, DATABASES, enable_db_pool, env

DEBUG = False
DJANGO_ADMIN_ENABLED = env.bool("DJANGO_ADMIN_ENABLED", default=False)  # audit R7
AUTH_COOKIES["SECURE"] = True
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_SSL_REDIRECT = True
SECURE_HSTS_SECONDS = 31_536_000
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
# Pool de connexions : 1 processus gunicorn × 8 fils → 8 connexions au plus (DB_POOL_MAX_SIZE=0 pour désactiver).
enable_db_pool(DATABASES["default"], env.int("DB_POOL_MAX_SIZE", default=8), env.int("DB_POOL_TIMEOUT", default=10))
