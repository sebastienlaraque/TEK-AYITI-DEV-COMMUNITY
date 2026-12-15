"""Argon2 borné pour une petite instance (512 Mo partagés entre Django, l'exécuteur et les exécutions).

Les réglages Argon2 par défaut de Django demandent 100 Mo et 8 fils par calcul : 8 connexions simultanées
(une par fil gunicorn) suffisent à dépasser la mémoire du conteneur, qui redémarre. Ici :
- paramètres OWASP « m=19 Mio, t=2, p=1 » (Argon2id) ;
- au plus ARGON2_MAX_CONCURRENT calculs à la fois (2 par défaut) : les suivants attendent leur tour.
Les anciens hachages (100 Mo) restent vérifiables et sont réécrits à la connexion suivante (must_update).
"""

import os
import threading

from django.contrib.auth.hashers import Argon2PasswordHasher

_slots = threading.BoundedSemaphore(max(1, int(os.environ.get("ARGON2_MAX_CONCURRENT", "2"))))


class BoundedArgon2PasswordHasher(Argon2PasswordHasher):
    time_cost = 2
    memory_cost = 19 * 1024  # Kio
    parallelism = 1

    def encode(self, password: str, salt: str) -> str:
        with _slots:
            return super().encode(password, salt)

    def verify(self, password: str, encoded: str) -> bool:
        with _slots:
            return super().verify(password, encoded)
