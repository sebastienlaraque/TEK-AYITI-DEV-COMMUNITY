# TEK-AYITI DevCommunity

Plateforme d'apprentissage du code pour les étudiants et les professeurs : exercices Python corrigés
automatiquement, parcours, suivi en direct, communautés, forum d'entraide, projets et administration.

**Learn Together. Build Together.**

## Fonctionnalités

| Pour | Fonctionnalités |
|---|---|
| Étudiants | parcours (cours › chapitres), exercices (Monaco, « Exécuter » dans le navigateur avec Pyodide, « Soumettre » corrigé par le serveur), Ma progression, palmarès, communautés, forum, messages au professeur, projets, profil public |
| Professeurs | création d'exercices et de tests (visibles/cachés, pondérés), import d'un dossier ou d'un .zip, fiche d'exercice proposée par IA (titre, consignes, niveau, indices ; mise en cache, relue avant publication), suivi en direct, suivi des étudiants, modération |
| Administrateurs | communautés (ouvertes/fermées, membres), utilisateurs et rôles, tableau de bord, modération, journal d'audit, réglages (validation des inscriptions), admin Django (`/django-admin/`) |

## Architecture

- **Backend** : Python 3.12, Django 5, DRF, JWT en cookies HttpOnly, PostgreSQL — Clean Architecture par
  contexte (`identity`, `learning`, `exercises`, `community`, `projects`, `admin_content`), contrats
  import-linter. Voir [docs/architecture.md](docs/architecture.md).
- **Frontend** : React 19, TypeScript strict, Vite, TanStack Query, Tailwind, i18n fr / en / ht.
- **Service d'exécution** (`executor/`) : processus séparé de Django, jamais exposé publiquement.

## Installation locale (Windows, sans Docker)

Prérequis : Python 3.12, Node 22, PostgreSQL 16+.

```powershell
# 1. Base de données (compte applicatif dédié, jamais « postgres »)
.\scripts\create-database.ps1

# 2. Backend
cd backend
python -m venv .venv
.\.venv\Scripts\pip install -r requirements-dev.txt
Copy-Item .env.example .env      # puis remplir les valeurs
.\.venv\Scripts\python manage.py migrate
.\.venv\Scripts\python manage.py createsuperuser
.\.venv\Scripts\python manage.py seed_demo      # facultatif : comptes et exercice de démonstration

# 3. Frontend
cd ..\frontend
npm ci
npm run dev                       # http://localhost:5173
```

Service d'exécution (dans un autre terminal, même `EXECUTOR_API_KEY` que `backend/.env`) :
`cd executor ; ..\backend\.venv\Scripts\python -m tek_executor.server`.

Exposition temporaire par tunnel Cloudflare : `.\scripts\start-cloudflare.ps1`.

## Tests et qualité

```powershell
cd backend
.\.venv\Scripts\python -m pytest            # tests unitaires et d'intégration
.\.venv\Scripts\python -m ruff check .
.\.venv\Scripts\python -m mypy .
cd ..\frontend
npm run typecheck ; npm run lint ; npm test ; npm run e2e
```

## Déploiement

Render (Blueprint `render.yaml`) : voir [docs/deployment.md](docs/deployment.md).
