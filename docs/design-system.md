# Système visuel « Atelier » (déc. 2026)

Toutes les couleurs, polices et rayons sont des jetons dans `frontend/src/index.css` ; les composants de
`frontend/src/shared/ui/` les consomment. Une page ne doit pas utiliser de couleur Tailwind brute
(`bg-red-600`, `text-slate-300`…) : passer par un jeton sémantique.

## Couleurs
| Jeton | Clair | Rôle |
|---|---|---|
| `brand-navy` / `sidebar` | #0B1F3B | Encre du logo : barre latérale, titres, panneau « à faire ensuite » |
| `primary` | #2563EB | Bleu signal du logo : action principale, focus, état actif |
| `sun` | #F2B705 | Seul accent chaud : progression, compteurs non lus, direct. Jamais du texte sur fond clair |
| `background` / `surface` | #F4F6F9 / #FFFFFF | Fond de l'app / surfaces |
| `success`, `warning`, `danger` (+ `-surface`) | | États, toujours en paire texte + fond (AA) |

Le thème sombre redéfinit les mêmes jetons (classe `.dark`).

## Typographie
- Titres : **Bricolage Grotesque** (variable, taille optique) — `font-display`, appliqué d'office à h1–h4.
- Texte : **Atkinson Hyperlegible Next** — conçue pour la lisibilité (0 barré, l/I/1 distincts), utile sur téléphone.
- Code : **JetBrains Mono** — uniquement pour du code, jamais pour des libellés.
- Titres de page : `pageTitleClass` (ou `PageHeader`) ; pas de capitales espacées pour les libellés (`SectionLabel`).

## Formes et profondeur
- Rayons : 12px surfaces (`rounded-card`), 8px boutons et champs, pilule pour les pastilles.
- Surfaces plates (bordure, pas d'ombre) ; `shadow-float` seulement pour ce qui flotte (dialogue, toast, menu).
- Tableaux : `tableHeadClass` pour l'en-tête.
- Une seule animation non déclenchée : les tests qui passent sur la page d'accueil (`.tek-reveal`), coupée si
  l'utilisateur refuse les animations.
