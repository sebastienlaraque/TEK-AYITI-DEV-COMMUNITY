"""Limites de débit de l'API (audit R3, R5).

Les taux viennent de settings.THROTTLE_RATES, relus à chaque requête (et non figés à l'import comme dans DRF),
et l'adresse du client est celle de shared.infrastructure.client_ip (IP réelle derrière les proxys de Render).
Compteurs dans le cache Django : par défaut en mémoire du processus (un seul processus gunicorn sur Render) ;
avec plusieurs processus, configurer un cache partagé (CACHES).
"""

from typing import Any

from django.conf import settings
from rest_framework.request import Request
from rest_framework.throttling import SimpleRateThrottle

from shared.infrastructure.client_ip import client_ip


class _SettingsRateThrottle(SimpleRateThrottle):
    def get_rate(self) -> str | None:
        return dict(getattr(settings, "THROTTLE_RATES", {})).get(self.scope)

    def get_ident(self, request: Request) -> str:
        return client_ip(request.META)


class IpThrottle(_SettingsRateThrottle):
    """Par adresse IP, connecté ou non. Sous-classer avec un « scope »."""

    def get_cache_key(self, request: Request, view: Any) -> str | None:
        return self.cache_format % {"scope": self.scope, "ident": self.get_ident(request)}


class UserThrottle(_SettingsRateThrottle):
    """Par compte connecté (par IP sinon)."""

    def get_cache_key(self, request: Request, view: Any) -> str | None:
        user = getattr(request, "user", None)
        ident = str(user.pk) if user is not None and getattr(user, "is_authenticated", False) else self.get_ident(request)
        return self.cache_format % {"scope": self.scope, "ident": ident}


class SignupThrottle(IpThrottle):
    scope = "signup"  # création de compte


class SubmitThrottle(UserThrottle):
    scope = "submit"  # soumissions corrigées par le service d'exécution


class PasswordChangeThrottle(UserThrottle):
    scope = "password"  # changement de mot de passe : l'ancien ne doit pas pouvoir être deviné (audit P7)


class ApiUserThrottle(UserThrottle):
    scope = "api"  # plafond général, large (l'interface interroge certaines pages toutes les 5 s)
