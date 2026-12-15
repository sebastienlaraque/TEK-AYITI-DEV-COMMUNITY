# Déploiement sur Render

Le dépôt contient un **Blueprint** (`render.yaml`) : une base PostgreSQL et un service web unique.

```
Render (HTTPS)
└── service web « tekayiti-devcommunity » (runtime Python, Linux)
    ├── gunicorn → Django (API /api/v1/, admin /django-admin/, frontend React compilé)
    └── service d'exécution (executor/) : processus séparé, écoute 127.0.0.1:9101 uniquement
└── base PostgreSQL « tekayiti-db » (compte applicatif tekayiti_app, jamais « postgres »)
```

Le frontend est servi par Django à la **même adresse** que l'API : les cookies HttpOnly et le contrôle CSRF
fonctionnent sans CORS.

## Mise en ligne

1. Pousser le dépôt sur GitHub (`main`).
2. Render → **New → Blueprint** → choisir le dépôt → **Apply**.
3. Attendre le premier déploiement (build ≈ 5 à 8 min : dépendances Python, `npm ci`, `vite build`).
4. Render → service → **Environment** : lire `SUPERADMIN_PASSWORD` (généré par Render).
5. Se connecter sur `https://<service>.onrender.com/connexion` avec `admin@edulink.ht` et ce mot de passe,
   puis **le changer** dans « Mon profil ». L'admin Django est sur `/django-admin/`.

## Ce que font les scripts

| Étape | Script | Contenu |
|---|---|---|
| Build | `scripts/render-build.sh` | `pip install`, `npm ci --include=dev`, `npm run build`, `collectstatic` |
| Démarrage | `scripts/render-start.sh` | `migrate`, `ensure_superadmin`, service d'exécution en arrière-plan, `gunicorn` |

`ensure_superadmin` ne crée le compte que s'il n'existe **aucun** super administrateur ; il ne bloque jamais
le démarrage (mot de passe refusé = avertissement dans les journaux) et n'affiche jamais le mot de passe.

## Variables d'environnement

| Variable | Origine | Rôle |
|---|---|---|
| `DATABASE_URL` | base Render | connexion PostgreSQL |
| `DJANGO_SETTINGS_MODULE` | `config.settings.render` | HTTPS, cookies Secure, HSTS, WhiteNoise |
| `DJANGO_SECRET_KEY` | générée | signature des sessions et des jetons |
| `EXECUTOR_API_KEY` | générée | clé partagée Django ↔ service d'exécution |
| `RENDER_EXTERNAL_HOSTNAME` | fournie par Render | `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS` |
| `SUPERADMIN_EMAIL` / `_NAME` / `_PASSWORD` | `render.yaml` (e-mail saisi dans Render) | premier super administrateur |
| `DJANGO_ALLOWED_HOSTS`, `FRONTEND_ORIGIN` | facultatives | domaine personnalisé (ex. `edulink.ht`) |
| `MAX_CONCURRENT_RUNS`, `STRICT_SANDBOX` | `render.yaml` | limites du service d'exécution ; `STRICT_SANDBOX=1` : refus de démarrer sans isolation vérifiée (espaces de noms ou bubblewrap) |
| `ANTHROPIC_API_KEY` | facultative, à ajouter à la main | active la « Fiche IA » (sinon : métadonnées déduites des tests, sans coût) |
| `AI_METADATA_MODEL` / `_EFFORT` / `_MAX_TOKENS` | facultatives | défaut `claude-opus-5-5` / `low` / `4000` ; `claude-haiku-5-5` pour réduire encore le coût |

## Génération des fiches d'exercice par IA

- Déclenchée **uniquement** par le bouton « Fiche IA » (import) ou « Générer » : jamais à la consultation.
- Contexte minimal : les fichiers **du seul exercice** — tests en priorité, signatures et docstrings du code
  (jamais le corps de la solution), extrait de l'énoncé ; environnements virtuels, caches et binaires exclus ;
  environ 14 000 caractères au plus.
- Réponse JSON imposée par un schéma (titre, description, consignes, difficulté BEGINNER / INTERMEDIATE /
  ADVANCED, indices, informations manquantes), effort `low`.
- Cache en base par empreinte du contenu (`admin_content_generated_metadata`, avec les tokens consommés) :
  un exercice inchangé ne coûte qu'un appel ; « Régénérer » force un nouvel appel.
- Contrôles avant enregistrement : fonctions des tests citées dans les consignes, indices qui ne recopient pas
  la solution, valeurs des tests cachés absentes du texte ; le professeur relit et modifie tout avant de créer.
- Correction, exécution des tests et validation des soumissions : backend uniquement, sans IA.

## Limites connues (à lire avant la production)

- **Plan gratuit** : le service s'endort après 15 min d'inactivité (premier chargement lent) et la base
  gratuite expire. Passer à un plan payant pour une vraie classe.
- **Isolation du code étudiant** : sur Render, le conteneur ne tourne pas en root ; le service d'exécution
  applique les limites de temps, de mémoire et de sortie (`setrlimit`), mais ne peut pas changer d'utilisateur
  système. C'est une isolation **partielle**, pas une sandbox sécurisée : n'y placez aucun secret au-delà de
  ceux du service. Pour une isolation forte, déployer `executor/` sur une machine dédiée (utilisateur sans
  droits, `STRICT_SANDBOX=1`) et pointer `EXECUTOR_URL` vers elle.
- **Fichiers** : les avatars sont stockés en base (pas de disque persistant nécessaire).
- **E-mails** : le backend console est utilisé ; configurer un fournisseur SMTP pour la réinitialisation
  de mot de passe.
