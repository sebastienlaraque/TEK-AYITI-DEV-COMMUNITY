# Audit de la source — TEK-AYITI DevCommunity

Date : 2026-12-06. Audit en lecture seule : aucun fichier source n'a été modifié.

## 1. Quelle source ?

| Emplacement | Contenu | Retenu |
|---|---|---|
| `github.com/sebastienlaraque/dev_community` (cloné dans `C:\Users\SL\tekayiti\source-dev_community`) | Template Vite + React + TS **non modifié** : 1 commit, 16 fichiers, aucune fonctionnalité TEK-AYITI | Non (rien à reprendre) |
| `C:\Users\SL\Desktop\tek-ayiti` (remote `github.com/sebastienlaraque/tek-ayiti`, commit `197ebd4`, 30/11/2026) | Plateforme complète React + FastAPI + PostgreSQL, ~10 400 lignes | **Oui — source de référence** (choix du propriétaire) |
| `C:\Users\SL\Desktop\tek-ayiti-devcommunity` | Version antérieure minimale (FastAPI + HTML/JS) | Non |

La source contient déjà un audit interne (`NOTES_AUDIT.md`) : bugs corrigés, mesures de performance, générateur d'exercices. Ses résultats de tests (35 réussis sur PostgreSQL) sont **cités, pas ré-exécutés**, pour ne pas écrire de caches ni de base SQLite dans le dossier source.

## 2. Stack de la source

| Couche | Technologie |
|---|---|
| Backend | Python 3.12, FastAPI, SQLAlchemy 2, Pydantic 2, argon2-cffi |
| Base | PostgreSQL (repli SQLite si `DATABASE_URL` absent), **pas d'outil de migration** (`create_all` + `ALTER TABLE` maison) |
| Frontend | React 18, Vite 5, React Router 6, CodeMirror, **JavaScript (pas de TypeScript)** |
| Exécution du code | Sous-processus local : Job Object Windows / rlimits / bubblewrap + audit hooks Python ; mode « remote » optionnel |
| Déploiement | Docker + Render, Vercel (serverless), tunnel Cloudflare |
| Qualité | ruff, mypy, ESLint, pytest (35 tests) |

## 3. Fonctionnalités existantes

### Identité et administration
- Inscription (avec approbation optionnelle par réglage), connexion, déconnexion, `/auth/me`.
- Rôles : `student`, `teacher`, `admin`, `super_admin` ; statuts `active` / `pending` / `disabled`.
- Sessions opaques en base (jeton haché SHA-256, cookie HttpOnly, 8 h) + jeton CSRF par session.
- Politique de mot de passe : 12 caractères min., liste de mots de passe courants, proximité nom/e-mail.
- Anti force brute : 5 échecs / e-mail, 30 / IP, fenêtre et blocage de 15 min.
- Révocation de toutes les sessions lors d'un changement de rôle ou de statut.
- Protection du dernier super administrateur actif.
- Journal d'audit des actions sensibles ; profil (bio, groupe, avatar redimensionné).
- **Absent** : réinitialisation du mot de passe par e-mail.

### Exercices (cœur de la source)
- Exercice : titre, description, consigne, difficulté, code de départ, solution (jamais envoyée à l'étudiant), nom du fichier étudiant, tentatives max., limite de temps, statut `draft` / `published` / `archived`, actif/inactif, verrou optimiste (`version`).
- Fichiers de test par exercice : `public` ou `hidden`, poids, message du professeur.
- Espace de travail étudiant : brouillon auto-sauvegardé, chronomètre serveur, **Exécuter** (tests publics, illimité, sans score) et **Soumettre** (tous les tests, consomme une tentative).
- Score = moyenne des fichiers de test pondérée par leur poids, arrondie (`services/scoring.py`) ; meilleur score retenu.
- Quota de tentatives protégé contre la concurrence (`SELECT … FOR UPDATE`), tentatives supplémentaires accordées par le professeur.
- Soumission finale verrouillée ; soumission automatique quand la limite de temps est atteinte.
- Panne d'exécution → `503` sans consommer de tentative.

### Organisation et suivi
- Dossiers imbriqués d'exercices (≈ parcours/modules).
- Progression étudiant, palmarès.
- Suivi en direct du professeur (code de l'élève, flux, dernier essai), réouverture d'une tentative.
- Suivi administrateur des étudiants et des enseignants, tableau de bord.
- Discussions privées étudiant ↔ auteur de l'exercice, compteur de non-lus.

### Génération d'exercices
- Import d'un dossier de fichiers de test → un exercice par fichier, généré par analyse AST (860 lignes, déterministe), cache par empreinte, traitement pas à pas, création en brouillon.

## 4. Modèle de données (source)

`users`, `auth_sessions`, `login_attempts`, `folders` (auto-référence), `exercises`, `test_files`, `submissions` (résultats JSON figés), `drafts` (PK composite étudiant+exercice, chronomètre, verrou), `messages`, `import_jobs`, `import_items`, `generation_cache`, `settings`, `audit_logs`.

Relations : `exercises.author_id → users`, `exercises.folder_id → folders`, `test_files → exercises` (cascade), `submissions → users/exercises` (cascade), `drafts → users/exercises`, `messages → exercises/users`.

## 5. Problèmes identifiés

### Architecture
| # | Constat | Conséquence |
|---|---|---|
| A1 | Logique métier dans les routeurs (quota, verrou, notation, chronomètre dans `routers/workspace.py`) | Non testable sans HTTP ni base ; duplication (`_grade` vs `submit`) |
| A2 | Aucune couche domaine : les modèles SQLAlchemy servent d'entités | Règles métier couplées à l'ORM |
| A3 | Pas de migrations versionnées : `create_all` + liste d'`ALTER TABLE` exécutée au démarrage | Aucun retour arrière, schéma dérivant, DDL au démarrage de l'API |
| A4 | Frontend en JavaScript, appels API directs dans les pages, cache maison | Pas de typage, pas de séparation domaine/présentation |
| A5 | Fonctionnalités Learning / Community / Projects / Badges / i18n absentes | À construire |

### Sécurité
| # | Constat | Gravité |
|---|---|---|
| S1 | Code étudiant exécuté **sur le serveur**. Sous Windows sans compte dédié, le niveau d'isolation détecté est « faible » ; `STRICT_SANDBOX=0` par défaut | Élevée (exécution de code arbitraire) |
| S2 | Identifiants entiers séquentiels exposés dans l'API (`/submissions/{id}`, `/users/{id}/avatar`, `/profiles/{id}`) | Moyenne (énumération) |
| S3 | Mot de passe de démonstration par défaut codé en dur (`config.py`, `DEMO_PASSWORD`) | Moyenne |
| S4 | Repli silencieux sur SQLite si `DATABASE_URL` manque | Moyenne (données perdues en production) |
| S5 | Contrôle d'origine uniquement si l'en-tête `Origin` est présent (compensé par le jeton CSRF) | Faible |
| S6 | E-mail réel du super administrateur commité dans `render.yaml` | Faible (donnée personnelle) |
| S7 | Avatars stockés en `BYTEA` dans la table `users` | Faible (performances, sauvegardes) |
| S8 | Pas de réinitialisation de mot de passe : un admin doit changer le mot de passe à la main | Fonctionnel |

Points forts à conserver : Argon2id, comparaison CSRF à temps constant, hachage de mot de passe factice contre l'énumération par timing, en-têtes de sécurité (CSP, HSTS, nosniff, frame DENY), `Cache-Control: no-store` sur l'API, jamais de solution ni de test caché envoyé à l'étudiant.

### Données
- Dates naïves en UTC (`datetime.now(UTC).replace(tzinfo=None)`) → utiliser `timestamptz`.
- Statuts et rôles en `VARCHAR` sans contrainte `CHECK`.
- `import_items.exercise_id` et `audit_logs.target_id` sans clé étrangère.
- `submissions.results` en `JSON` au lieu de `JSONB`.

### Bugs (déjà corrigés dans la source, à ne pas réintroduire)
1. Mise à jour partielle d'un exercice qui effaçait les champs non envoyés → PATCH sémantique.
2. Ouverture d'un exercice comptée comme « écriture » dans le suivi → distinguer `edited_at` et ouverture.

## 6. Décisions de reconstruction

| Sujet | Source | Cible | Raison |
|---|---|---|---|
| Rôles | student / teacher / admin / super_admin | **student / mentor / admin** | Cahier des charges. `teacher → mentor`. La garde « dernier super admin » devient « dernier admin actif ». |
| Session | Session opaque en base + CSRF | **SimpleJWT en cookies HttpOnly** (access 15 min, refresh 7 j avec rotation et liste noire) + CSRF Django | Cahier des charges ; on garde la révocation (liste noire des refresh au changement de rôle/statut). |
| Hachage | Argon2id | Argon2id (`Argon2PasswordHasher` Django) | Conservé. |
| Politique mot de passe | Règles maison | Validateurs Django + validateur maison (liste courante, proximité nom/e-mail) | Conservé. |
| Anti force brute | Table `login_attempts` | Conservé dans `identity` (même seuils) | Conservé. |
| Exécution du code | Sous-processus serveur | **Pyodide dans un Web Worker**, port `CodeExecutor` côté backend pour un futur service isolé | Cahier des charges + supprime S1. |
| Tests cachés | Exécutés sur le serveur | **Jamais envoyés au navigateur.** Seuls les tests visibles tournent dans Pyodide ; la soumission est enregistrée `client_reported` ; les tests cachés restent `pending_verification` jusqu'au service d'exécution isolé | Un test envoyé au navigateur n'est plus caché ; un résultat calculé par le navigateur n'est pas une preuve. |
| Score | Moyenne pondérée par fichier | Même formule (objet de domaine `Score`), marquée `client_reported` | Conservé. |
| Quota de tentatives | `FOR UPDATE` sur l'utilisateur | Use case transactionnel + verrou de ligne | Conservé. |
| Dossiers | Arbre libre | **Parcours → Modules → Leçons**, exercices rattachés aux leçons | Cahier des charges. |
| Messages privés | Par exercice | **Questions / Réponses / Votes / Réponse acceptée / Modération** (Community) | Cahier des charges. |
| Suivi en direct, génération d'exercices depuis des tests, palmarès, avatars | Présents | **Backlog** (`docs/backlog.md`) | Hors périmètre du cahier des charges ; à reprendre après le socle. |
| Identifiants | Entiers | **UUID** | Cahier des charges + S2. |
| Migrations | Maison | Migrations Django versionnées | A3. |
| Déploiement | Docker, Render, Vercel | Windows local, venv, PostgreSQL local, scripts PowerShell | Cahier des charges (pas de Docker). |
