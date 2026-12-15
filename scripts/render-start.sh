#!/usr/bin/env bash
# Démarrage Render : migrations, premier super admin, service d'exécution (local au conteneur), puis l'API.
set -euo pipefail
cd "$(dirname "$0")/../backend"

python manage.py migrate --noinput
python manage.py ensure_superadmin

# Service d'exécution du code étudiant : processus SÉPARÉ de Django, écoute uniquement 127.0.0.1:9101.
# Au plus MAX_CONCURRENT_RUNS exécutions simultanées (les suivantes attendent leur tour).
# Environnement VIDÉ (env -i) : l'exécuteur ne reçoit que sa clé, jamais DATABASE_URL ni DJANGO_SECRET_KEY.
# STRICT_SANDBOX=1 (render.yaml) : refus de démarrer si le code étudiant ne peut pas être isolé.
(cd ../executor && exec env -i PATH="$PATH" HOME="${TMPDIR:-/tmp}" LANG=C.UTF-8 \
  EXECUTOR_API_KEY="$EXECUTOR_API_KEY" STRICT_SANDBOX="${STRICT_SANDBOX:-1}" \
  EXECUTOR_HOST=127.0.0.1 EXECUTOR_PORT=9101 MAX_CONCURRENT_RUNS="${MAX_CONCURRENT_RUNS:-2}" \
  "$(command -v python)" -m tek_executor.server) &

# Mémoire : un seul processus Django (≈ 100 Mo) avec plusieurs threads suffit, l'application attend surtout
# PostgreSQL et l'exécuteur. --max-requests recycle le processus pour borner la mémoire sur la durée ;
# /dev/shm évite des écritures disque à chaque battement de cœur du worker.
# Journal d'accès SANS paramètres d'URL ni Referer : les recherches (noms, adresses…) n'y apparaissent jamais en clair.
exec gunicorn config.wsgi:application \
  --bind "0.0.0.0:${PORT:-10000}" \
  --workers "${WEB_CONCURRENCY:-1}" --threads "${GUNICORN_THREADS:-8}" --timeout 60 \
  --max-requests 1000 --max-requests-jitter 100 --worker-tmp-dir /dev/shm \
  --forwarded-allow-ips="*" --access-logfile - \
  --access-logformat '%(t)s "%(m)s %(U)s" %(s)s %(b)s %(M)sms'
