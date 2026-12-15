from .base import *  # noqa: F403
from .base import DATABASES

PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]  # tests rapides uniquement
DATABASES["default"]["TEST"] = {"NAME": "test_tekayiti_devcommunity"}
EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
MIDDLEWARE = [m for m in MIDDLEWARE if "whitenoise" not in m]  # noqa: F405 — pas de fichiers statiques en test
# Parcours complets par défaut en test (codes OTP) ; les cas désactivés sont testés avec override_settings.
EMAIL_VERIFICATION = True
PASSWORD_SELF_RESET = True
# Limites de débit neutralisées pour la suite (compteurs partagés entre tests) ; testées avec override_settings.
THROTTLE_RATES = {"api": "100000/hour", "signup": "100000/hour", "email_code": "100000/hour", "submit": "100000/hour"}
