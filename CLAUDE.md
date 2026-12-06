# CLAUDE.md — TEK-AYITI DevCommunity

Règles permanentes. Détails : `docs/architecture.md`, décisions issues de l'ancien projet : `docs/source-audit.md`.

## Environnement
- Windows, PowerShell, **pas de Docker**. Python 3.12 (`backend/.venv`), Node ≥ 20, PostgreSQL local (port 5432).
- Base `tekayiti_devcommunity`, utilisateur applicatif `tekayiti_app` (jamais `postgres`, jamais SUPERUSER).
- Secrets uniquement dans `backend/.env` (non versionné). Ne jamais afficher un mot de passe dans une sortie.

## Commandes
- Backend : `cd backend; .\.venv\Scripts\python -m pytest` · `ruff check .` · `mypy .` · `lint-imports`
- Frontend : `cd frontend; npm run test` · `npm run typecheck` · `npm run lint` · `npm run e2e`
- Base : `scripts\check-postgres.ps1`, `scripts\create-database.ps1`, `scripts\migrate.ps1`, `scripts\seed.ps1`

## Architecture (non négociable)
- Backend : `backend/contexts/<ctx>/{domain,application,infrastructure,interface,tests}`.
  `domain` n'importe jamais Django/DRF. Logique métier dans les use cases. Vues DRF minces. Erreurs → `DomainError` + handler central.
- Frontend : `src/features/<ctx>/{domain,application,infrastructure,presentation}`.
  Component → Hook → Use Case → Repository → API. DTO convertis en objets de domaine (Zod). Zustand = état UI seulement.
- UUID partout. Transactions explicites via `UnitOfWork`.
- Code étudiant : uniquement Pyodide dans un Web Worker ; résultat `client_reported`. Tests cachés jamais envoyés au navigateur.

## Conventions
- Interface en français par défaut ; textes via i18n (fr, en, ht).
- Rôles : `student`, `mentor`, `admin`.
- Un commit par étape validée (Conventional Commits). Pas de push forcé.
- Ne jamais annoncer un test réussi sans l'avoir exécuté.

## Efficacité
- Recherches ciblées (Grep/Glob) ; ignorer `node_modules`, `.venv`, `dist`, `*/migrations/`.
- Ne pas relire un fichier déjà en contexte ; éditer plutôt que réécrire.
