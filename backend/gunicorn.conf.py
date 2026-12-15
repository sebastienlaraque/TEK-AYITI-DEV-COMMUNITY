"""Configuration gunicorn chargée automatiquement (fichier ./gunicorn.conf.py du dossier backend).

Les options de lancement restent dans scripts/render-start.sh ; ce fichier n'ajoute qu'un durcissement.
"""
import ctypes
import sys


def on_starting(server):  # type: ignore[no-untyped-def]
    """Processus maître non « dumpable » (hérité par les workers) : un processus du même utilisateur, comme le
    code étudiant sur un hébergement sans uid dédié, ne peut plus lire /proc/<pid>/environ (DATABASE_URL,
    DJANGO_SECRET_KEY…) ni la mémoire de Django."""
    if sys.platform == "linux":
        try:
            if ctypes.CDLL(None).prctl(4, 0, 0, 0, 0) != 0:  # PR_SET_DUMPABLE = 0
                server.log.warning("PR_SET_DUMPABLE refusé : environnement de Django lisible par le même utilisateur.")
        except (OSError, AttributeError):
            server.log.warning("prctl indisponible : environnement de Django non protégé.")
