# Architecture cible

## Vue d'ensemble

```
frontend/  React 18 + TS strict + Vite   ──HTTP JSON (cookies HttpOnly + X-CSRFToken)──►  backend/  Django 5 + DRF
   └─ Web Worker Pyodide (exécution Python côté navigateur)                                   └─ PostgreSQL (local)
```

Monorepo, sans Docker. Le frontend parle uniquement à `/api/v1/*` (proxy Vite en dev, même origine en prod).

## Backend — Clean Architecture par bounded context

```
backend/
  config/                 settings (base, dev, test, prod), urls, wsgi
  shared/                 shared kernel
    domain/               Entity, ValueObject, DomainError, Clock, ids (UUID)
    application/          UnitOfWork (port), Result, pagination
    infrastructure/       DjangoUnitOfWork (transaction.atomic), base models (UUID, timestamps)
    interface/            exception handler DRF central, permissions, auth cookies
  contexts/
    identity/  learning/  exercises/  community/  projects/  admin_content/
      domain/             entités, value objects, règles, interfaces de repositories (Protocol)
      application/        use cases (1 classe = 1 cas), DTO d'entrée/sortie
      infrastructure/     modèles Django, mappers ORM ↔ domaine, repositories, migrations
      interface/          serializers, vues DRF minces, urls
      tests/              unit (domaine, use cases avec faux repositories), integration (repositories, API)
```

### Règles de dépendance (vérifiées par import-linter)
1. `domain` n'importe ni Django, ni DRF, ni `infrastructure`, ni `interface`.
2. `application` n'importe que `domain` et `shared.domain` / `shared.application`.
3. `infrastructure` implémente les ports de `domain` / `application`.
4. `interface` appelle les use cases ; une vue ne contient aucune règle métier.
5. Un contexte n'importe pas l'intérieur d'un autre contexte : il passe par son `application` (façade publique) ou par des identifiants.

### Flux d'une requête
`View DRF → Serializer (validation de forme) → UseCase.execute(cmd) → Repository (port) → DjangoRepository → ORM`
Le use case ouvre la transaction via `UnitOfWork`. Les erreurs de domaine (`DomainError` et sous-classes) sont traduites en réponses HTTP par un handler unique (`shared/interface/exceptions.py`), format :
`{"error": {"code": "attempts_exhausted", "message": "…", "details": {…}}}`.

### Authentification
- SimpleJWT. Access (15 min) et refresh (7 j, rotation + liste noire) posés en cookies `HttpOnly`, `SameSite=Lax`, `Secure` en prod.
- Classe d'authentification DRF lisant le cookie ; CSRF Django imposé sur les méthodes non sûres.
- Changement de rôle ou désactivation → tous les refresh du compte en liste noire.
- Réinitialisation du mot de passe : jeton à usage unique (générateur Django), e-mail via backend console en dev.

## Frontend — feature-sliced, couches internes

```
frontend/src/
  app/                    providers (QueryClient, Router, Theme, i18n), routes, layouts
  shared/
    ui/                   design system (jetons Tailwind, voir docs/design-system.md)
    lib/                  http client (fetch + CSRF + refresh), erreurs, utils
    i18n/                 fr (défaut), en, ht
  features/<context>/
    domain/               types et règles pures (aucun import React)
    application/          use cases (fonctions pures prenant un repository)
    infrastructure/       repository HTTP, DTO, mappers DTO → domaine (Zod)
    presentation/         hooks TanStack Query, composants, pages
```

Chaîne imposée : `Component → Hook → Use Case → Repository → API`. Un composant n'importe jamais `infrastructure`. Zustand : état d'interface uniquement (thème, menu, langue).

## Exécution Python

- `features/exercises/infrastructure/pyodide.worker.ts` charge Pyodide, écrit le fichier étudiant et les tests **visibles**, exécute avec limite de temps (le worker est tué au-delà).
- Le résultat est envoyé au backend avec `verification = "client_reported"`. Le backend ne le présente jamais comme vérifié.
- Port backend `CodeExecutionService` (domaine `exercises`) : implémentation actuelle `NullExecutionService` (tests cachés → `pending_verification`). Un futur service isolé (conteneur/VM dédié, hors processus Django) implémentera ce port sans changer les use cases.
- Ceci **n'est pas** une sandbox serveur sécurisée.
- Correction côté serveur (`executor/`) : le harnais sépare le processus correcteur (tests cachés, note) du processus qui exécute le code étudiant. Les objets de l'étudiant restent dans ce dernier ; le correcteur les manipule par requêtes et ne compare que des valeurs simples. Seuls les fichiers de test qui font de l'introspection (inspect, fixtures pytest, classes propres à l'enseignant…) sont encore corrigés dans un seul processus, avec détection des modifications. Détails : section « correction isolée » de `executor/tek_executor/harness.py`.

## Décisions (ADR courts)

| # | Décision | Alternative écartée |
|---|---|---|
| 1 | Entités de domaine en `dataclass` pures + mappers | Utiliser les modèles Django comme entités (couplage ORM) |
| 2 | Un seul projet Django, contextes = apps Django sous `contexts/` | Microservices (inutile à cette échelle) |
| 3 | Les migrations vivent dans `infrastructure` (label d'app = contexte) | Migrations globales |
| 4 | UUIDv4 en clé primaire partout | Entiers (énumération, cf. audit S2) |
| 5 | `timestamptz` + JSONB | Dates naïves, JSON |
| 6 | Tests cachés jamais envoyés au client | Envoi « obfusqué » (illusoire) |
