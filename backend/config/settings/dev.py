from .base import *  # noqa: F403
from .base import INSTALLED_APPS

# `manage.py runserver` servi par Daphne (ASGI) : le WebSocket du live coding marche aussi en local.
INSTALLED_APPS = ["daphne", *INSTALLED_APPS]
