# Backlog

## Plan de reconstruction (étapes)

| # | Étape | État |
|---|---|---|
| 1 | Audit de la source | ✅ `docs/source-audit.md` |
| 2 | Documentation des fonctionnalités existantes | ✅ `docs/source-audit.md` §3 |
| 3 | Architecture cible | ✅ `docs/architecture.md` |
| 4 | Structure du nouveau projet | ⏳ |
| 5 | Environnement (venv, Node, outils qualité) | ⏳ |
| 6 | PostgreSQL (scripts, base, utilisateur) | ⏳ — nécessite un accès administrateur PostgreSQL |
| 7 | Shared Kernel + design system | ⏳ |
| 8 | Identity | ⏳ |
| 9 | Learning | ⏳ |
| 10 | Exercises (Pyodide) | ⏳ |
| 11 | Community | ⏳ |
| 12 | Projects | ⏳ |
| 13 | Admin Content | ⏳ |
| 14 | Intégration complète | ⏳ |
| 15 | Tests et audit de sécurité | ⏳ |
| 16 | Documentation | ⏳ |
| 17 | Publication GitHub | ⏳ |

## Fonctionnalités de la source reportées (hors cahier des charges)

| Fonctionnalité source | Priorité | Remarque |
|---|---|---|
| Service d'exécution isolé côté serveur (tests cachés vérifiés) | Haute | Implémente le port `CodeExecutionService` ; hors processus Django |
| Génération d'exercices depuis des fichiers de test (analyse AST) | Moyenne | Reprendre `services/generator.py` de la source dans `admin_content` |
| Suivi en direct du mentor (code, dernier essai, chronomètre) | Moyenne | Bug connu de la source à ne pas réintroduire : ouverture ≠ écriture |
| Limite de temps + soumission automatique | Moyenne | Horodatage serveur uniquement |
| Palmarès | Basse | |
| Avatars | Basse | Stockage fichier, pas en base |
| Messages privés étudiant ↔ mentor | Basse | Community couvre le Q&R public |
