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

cd backend
python manage.py collectstatic --noinput
