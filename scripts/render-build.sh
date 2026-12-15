#!/usr/bin/env bash
# Build Render (Linux) : dépendances Python, frontend compilé, fichiers statiques de l'admin Django.
set -euo pipefail
cd "$(dirname "$0")/.."

python -m pip install --upgrade pip
pip install -r backend/requirements.txt

pushd frontend
npm ci --include=dev          # les outils de build (vite, typescript) sont des devDependencies
npm run build
popd
# Versions compressées (.br Brotli et .gz) du frontend, servies automatiquement par WhiteNoise selon le navigateur.
python -m whitenoise.compress frontend/dist

cd backend
python manage.py collectstatic --noinput
