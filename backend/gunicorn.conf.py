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


class _PrivateAccessLog:
    """Journal d'accès uvicorn sans IP ni paramètres d'URL (recherches, noms, adresses jamais en clair)."""

    def filter(self, record):  # type: ignore[no-untyped-def]
        args = record.args
        if isinstance(args, tuple) and len(args) == 5:  # requête HTTP
            _client, method, path, version, status = args
            record.args = ("-", method, str(path).split("?", 1)[0], version, status)
        elif isinstance(args, tuple) and len(args) >= 2 and "WebSocket" in str(record.msg):  # WebSocket
            record.args = ("-", str(args[1]).split("?", 1)[0], *args[2:])
        return True


def post_worker_init(worker):  # type: ignore[no-untyped-def]
    import logging

    for name in ("uvicorn.access", "uvicorn.error"):
        logging.getLogger(name).addFilter(_PrivateAccessLog())
