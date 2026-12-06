# Backlog

## Plan de reconstruction (étapes)

| # | Étape | État |
|---|---|---|
| 1 | Audit de la source | ✅ `docs/source-audit.md` |
| 2 | Documentation des fonctionnalités existantes | ✅ `docs/source-audit.md` §3 |
| 3 | Architecture cible | ✅ `docs/architecture.md` |
| 4 | Structure du nouveau projet | ✅ |
| 5 | Environnement (venv, Node, outils qualité) | ✅ |
| 6 | PostgreSQL (scripts, base, utilisateur) | ✅ |
| 7 | Shared Kernel + design system | ✅ |
| 8 | Identity | ✅ |
| 9 | Learning | ✅ (dossiers, progression, palmarès, suivi) |
| 10 | Exercises (Pyodide) | ✅ (backend, écrans, exécuteur) |
| 11 | Community | ✅ (forum, discussions privées) |
| 12 | Projects | ✅ |
| 13 | Admin Content | ✅ (modération, import, réglages, audit, tableau de bord) |
| 14 | Intégration complète | ✅ (plus aucune tuile « Bientôt disponible ») |
| 15 | Tests et audit de sécurité | ⏳ (tests ✅ : 140 backend, 79 frontend, e2e ; audit de sécurité à faire) |
| 16 | Documentation | ⏳ (README, déploiement ✅ ; erd, api, security, testing à faire) |
| 17 | Publication GitHub | ✅ (main, Blueprint Render) |

## Parité avec l'ancien projet tek-ayiti (décision du 2026-12-06 : reprendre TOUTES ses fonctionnalités)

Exécution : « Exécuter » = tests visibles dans le navigateur (Pyodide) ; « Soumettre » = tous les tests (cachés compris)
dans le service `executor/` (processus séparé de Django, bac à sable repris de l'ancien projet, 127.0.0.1 + clé d'API).

| # | Fonctionnalité de l'ancien projet | Contexte cible | État |
|---|---|---|---|
| 1 | Comptes, rôles, sessions, anti force brute, profil | identity | ✅ |
| 2 | Service d'exécution isolé (bac à sable Windows/Linux) | executor/ | ✅ |
| 3 | Exercices : consigne, difficulté, code de départ, solution cachée, fichier étudiant, tentatives, brouillon/publié/archivé, actif/inactif, verrou optimiste | exercises | ✅ |
| 4 | Fichiers de test publics/cachés, poids, message du mentor | exercises | ✅ |
| 5 | Espace étudiant : brouillon auto, chronomètre serveur, Exécuter, Soumettre, quota, soumission finale verrouillée, limite de temps + soumission auto | exercises | ✅ |
| 6 | Notation pondérée, meilleur score, historique et détail des soumissions | exercises | ✅ |
| 7 | Mentor : soumissions par exercice, rouvrir une tentative, suppression de soumission (admin) | exercises | ✅ |
| 8 | Dossiers imbriqués d'exercices | learning (parcours/modules) | ✅ |
| 9 | Ma progression, palmarès | learning / exercises | ✅ |
| 10 | Suivi en direct (code de l'élève, dernier essai, inactivité) | exercises (mentor) | ✅ |
| 11 | Suivi admin des étudiants et des mentors, tableau de bord | admin_content | ✅ |
| 12 | Import d'un dossier de tests + génération automatique d'exercices (AST, cache) | admin_content | ✅ |
| 13 | Discussions étudiant ↔ auteur de l'exercice, non-lus | community | ✅ |
| 14 | Profil public, avatar | identity | ✅ |
| 15 | Réglages (approbation des inscriptions), journal d'audit | admin_content | ✅ |

## Super administrateur Django (2026-12-06)

- `/django-admin/` : réservé aux comptes `is_superuser` **et** rôle admin, actifs ; même anti force brute que l'API.
- Créer : `python manage.py createsuperuser` (politique de mot de passe du domaine) ou
  `python manage.py set_role <email> admin --superuser` pour un compte existant.
- Rétrograder un compte (rôle ≠ admin) retire aussi `is_superuser`.
