"""Adresse IP du visiteur, pour l'anti force brute (audit M1).

Derrière des proxys, REMOTE_ADDR est l'adresse du dernier proxy, commune à tous les visiteurs : un seul compteur
« ip: » bloquerait tout le monde. On lit alors X-Forwarded-For en partant de la DROITE : chaque proxy de
confiance (settings.TRUSTED_PROXY_HOPS) y ajoute l'adresse de celui qui l'a contacté. Les entrées plus à gauche
sont fournies par le client lui-même et ne sont jamais utilisées.
"""

import ipaddress
from typing import Any

from django.conf import settings


def _valid(ip: str) -> str | None:
    try:
        return str(ipaddress.ip_address(ip.strip()))
    except ValueError:
        return None


def client_ip(meta: Any) -> str:
    remote = str(meta.get("REMOTE_ADDR", "") or "unknown")
    hops = int(getattr(settings, "TRUSTED_PROXY_HOPS", 0) or 0)
    if hops <= 0:
        return remote
    chain = [p for p in str(meta.get("HTTP_X_FORWARDED_FOR", "")).split(",") if p.strip()]
    if not chain:
        return remote
    # Chaîne plus courte que prévu : aucune entrée ajoutée par le client, la plus à gauche est celle du client.
    candidate = chain[-hops] if len(chain) >= hops else chain[0]
    return _valid(candidate) or remote
