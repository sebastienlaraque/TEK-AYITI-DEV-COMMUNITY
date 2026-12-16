from .base import *  # noqa: F403
from .base import DATABASES

PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]  # tests rapides uniquement
DATABASES["default"]["TEST"] = {"NAME": "test_tekayiti_devcommunity"}
MIDDLEWARE = [m for m in MIDDLEWARE if "whitenoise" not in m]  # noqa: F405 — pas de fichiers statiques en test
# Limites de débit neutralisées pour la suite (compteurs partagés entre tests) ; testées avec override_settings.
THROTTLE_RATES = {"api": "100000/hour", "signup": "100000/hour", "submit": "100000/hour", "password": "100000/hour"}
CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}  # tests rapides et isolés
