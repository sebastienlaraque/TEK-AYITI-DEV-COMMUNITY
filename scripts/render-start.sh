#!/usr/bin/env bash
# Démarrage Render : migrations, premier super admin, service d'exécution (local au conteneur), puis l'API.
set -euo pipefail
cd "$(dirname "$0")/../backend"

python manage.py migrate --noinput
python manage.py ensure_superadmin

# Service d'exécution du code étudiant : processus SÉPARÉ de Django, écoute uniquement 127.0.0.1:9101.
(cd ../executor && EXECUTOR_HOST=127.0.0.1 EXECUTOR_PORT=9101 python -m tek_executor.server) &

exec gunicorn config.wsgi:application \
  --bind "0.0.0.0:${PORT:-10000}" \
  --workers "${WEB_CONCURRENCY:-2}" --threads 4 --timeout 60 \
  --forwarded-allow-ips="*" --access-logfile -
