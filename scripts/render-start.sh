#!/usr/bin/env bash
# Démarrage Render : migrations, premier super admin, service d'exécution (local au conteneur), puis l'API.
set -euo pipefail
cd "$(dirname "$0")/../backend"

# Base partagée avec le nouveau backend (Alembic) : recrée les tables internes de Django s'il les a supprimées.
python manage.py restore_django_tables
python manage.py migrate --noinput
python manage.py ensure_superadmin

# Service d'exécution du code étudiant : processus SÉPARÉ de Django, écoute uniquement 127.0.0.1:9101.
# Au plus MAX_CONCURRENT_RUNS exécutions simultanées (les suivantes attendent leur tour).
# Environnement VIDÉ (env -i) : l'exécuteur ne reçoit que sa clé, jamais DATABASE_URL ni DJANGO_SECRET_KEY.
# STRICT_SANDBOX=1 (render.yaml) : refus de démarrer si le code étudiant ne peut pas être isolé.
(cd ../executor && exec env -i PATH="$PATH" HOME="${TMPDIR:-/tmp}" LANG=C.UTF-8 \
  EXECUTOR_API_KEY="$EXECUTOR_API_KEY" STRICT_SANDBOX="${STRICT_SANDBOX:-1}" \
  EXECUTOR_HOST=127.0.0.1 EXECUTOR_PORT=9101 MAX_CONCURRENT_RUNS="${MAX_CONCURRENT_RUNS:-1}" \
  "$(command -v python)" -m tek_executor.server) &

# Mémoire : un seul processus Django (≈ 100 Mo) avec plusieurs threads suffit, l'application attend surtout
# PostgreSQL et l'exécuteur. /dev/shm évite des écritures disque à chaque battement de cœur du worker.
# ASGI (uvicorn) : HTTP + WebSocket du live coding. Un seul processus web : les salles de live coding et la
# couche Channels sont en mémoire (voir config/settings/base.py). Les vues Django synchrones tournent dans
# des threads (asgiref), comme les --threads de l'ancien worker WSGI.
# Pas de --max-requests : un recyclage du processus fermerait les séances de live coding en cours.
# Journal d'accès : uvicorn écrit lui-même les lignes ; gunicorn.conf.py en retire l'IP et les paramètres d'URL.
# Pas de --forwarded-allow-ips="*" (audit P3) : uvicorn prendrait alors l'entrée la plus à GAUCHE de
# X-Forwarded-For, fournie par le client, comme REMOTE_ADDR. L'IP du visiteur est lue par client_ip()
# (shared/infrastructure/client_ip.py) en partant de la droite, selon TRUSTED_PROXY_HOPS.
exec gunicorn config.asgi:application -k uvicorn_worker.UvicornWorker \
  --bind "0.0.0.0:${PORT:-10000}" \
  --workers 1 --timeout 60 --worker-tmp-dir /dev/shm \
  --access-logfile -
