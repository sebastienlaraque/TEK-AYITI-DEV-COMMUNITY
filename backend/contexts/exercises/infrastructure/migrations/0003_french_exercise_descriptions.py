"""Descriptions françaises structurées (Description / Consignes / Exemples / Remarque) de dix exercices existants.

Ne touche qu'à `short_description` et `instructions` : tests, solutions, statuts et soumissions restent intacts.
Un exercice est reconnu par son titre ou par un identifiant présent dans son code ou ses tests ; s'il n'existe pas, rien ne change.
"""

import re

from django.db import migrations
from django.db.models import F
from django.utils import timezone

FENCE = "```"

SPECS = [
    {
        "titles": ["decimal to binary", "conversion décimal vers binaire"],
        "marker": "decimal_to_binary",
        "short": "Écrivez une fonction decimal_to_binary(n) qui convertit un entier positif ou nul "
                 "en sa représentation binaire sous forme de chaîne de caractères.",
        "instructions": f"""### Description
Écrivez une fonction `decimal_to_binary(n)` qui convertit un nombre entier positif ou nul en sa représentation binaire, sous forme de chaîne de caractères.

### Consignes
- Utilisez des divisions successives par 2.
- N'utilisez pas `bin()` ni `format()`.
- Ne mettez pas le préfixe `0b`.
- Si `n` vaut `0`, retournez `"0"`.

### Exemples
{FENCE}python
decimal_to_binary(5)    # "101"
decimal_to_binary(10)   # "1010"
decimal_to_binary(0)    # "0"
{FENCE}""",
    },
    {
        "titles": ["text to ascii", "conversion de texte en codes ascii"],
        "marker": "text_to_ascii",
        "short": "Écrivez une fonction text_to_ascii(text) qui convertit chaque caractère d'une chaîne "
                 "en son code numérique avec ord() et retourne les résultats dans une liste.",
        "instructions": f"""### Description
Écrivez une fonction `text_to_ascii(text)` qui convertit chaque caractère d'une chaîne en son code numérique à l'aide de `ord()`, et retourne les résultats dans une liste.

### Consignes
- Prenez en compte les espaces et la ponctuation.
- Retournez une liste d'entiers.
- Si le texte est vide, retournez `[]`.

### Exemples
{FENCE}python
text_to_ascii("Hi")   # [72, 105]
text_to_ascii("A")    # [65]
text_to_ascii("")     # []
{FENCE}""",
    },
    {
        "titles": ["classify a pixel color", "classification d'une couleur de pixel"],
        "marker": "classify_color",
        "short": "Écrivez une fonction classify_color(r, g, b) qui identifie une couleur à partir de ses "
                 "trois composantes RGB (Rouge, Vert, Bleu), comprises entre 0 et 255.",
        "instructions": f"""### Description
Écrivez une fonction `classify_color(r, g, b)` qui identifie une couleur à partir de ses trois composantes RGB (Rouge, Vert, Bleu), comprises entre 0 et 255.

### Consignes
Appliquez les règles suivantes, dans cet ordre :
1. Une valeur hors de l'intervalle 0–255 : retournez `"invalid"`.
2. Toutes les valeurs sont inférieures à 50 : retournez `"black"`.
3. Toutes les valeurs sont supérieures à 200 : retournez `"white"`.
4. L'écart entre la valeur maximale et la valeur minimale est inférieur à 30 : retournez `"gray"`.
5. Sinon, retournez la couleur dominante : `"red"`, `"green"` ou `"blue"`.

### Exemples
{FENCE}python
classify_color(255, 0, 0)       # "red"
classify_color(0, 0, 0)         # "black"
classify_color(128, 128, 140)   # "gray"
classify_color(300, 0, 0)       # "invalid"
{FENCE}

### Remarque importante
En cas d'égalité pour la couleur dominante, privilégiez le rouge, puis le vert, puis le bleu.""",
    },
    {
        "titles": ["name that data type", "identifier un type de données"],
        "marker": "datatype_name",
        "short": "Écrivez une fonction datatype_name(value) qui identifie le type d'une valeur Python "
                 "et retourne son nom sous forme de chaîne de caractères.",
        "instructions": f"""### Description
Écrivez une fonction `datatype_name(value)` qui identifie le type d'une valeur Python et retourne son nom sous forme de chaîne de caractères.

### Consignes
Retournez le nom correspondant au type de la valeur :

| Type Python | Résultat |
|---|---|
| `int` | `"integer"` |
| `float` | `"float"` |
| `str` | `"string"` |
| `bool` | `"boolean"` |
| `list` | `"list"` |
| `tuple` | `"tuple"` |
| `dict` | `"dictionary"` |
| `set` | `"set"` |
| `None` | `"none"` |
| Autre type | `"unknown"` |

### Exemples
{FENCE}python
datatype_name(42)        # "integer"
datatype_name("hello")   # "string"
datatype_name(True)      # "boolean"
datatype_name(None)      # "none"
{FENCE}

### Remarque importante
Vérifiez `bool` avant `int` : en Python, les booléens sont une sous-classe des entiers, donc `isinstance(True, int)` vaut `True`.""",
    },
    {
        "titles": ["greeting card", "carte de bienvenue"],
        "marker": "Next year you will be",
        "short": "Écrivez un programme qui lit le nom et l'âge d'une personne, puis affiche un message "
                 "de bienvenue et son âge pour l'année suivante.",
        "instructions": f"""### Description
Écrivez un programme Python (pas une fonction) qui lit le nom et l'âge d'une personne, puis affiche un message de bienvenue et son âge pour l'année suivante.

### Consignes
1. Lisez le nom sur la première ligne.
2. Lisez l'âge (un entier) sur la deuxième ligne.
3. Calculez l'âge augmenté de 1.
4. Affichez exactement deux lignes, au format montré dans l'exemple.

### Exemples
Entrée :

{FENCE}
Ana
18
{FENCE}

Sortie attendue :

{FENCE}
Hello, Ana!
Next year you will be 19 years old.
{FENCE}

### Remarque importante
Utilisez `input()` sans message (pas `input("Nom : ")`) : tout texte supplémentaire apparaîtrait dans la sortie et la ferait échouer.""",
    },
    {
        "titles": ["rectangle calculator", "calculateur de rectangle"],
        "marker": "rectangle_stats",
        "short": "Écrivez une fonction rectangle_stats(width, height) qui calcule la surface et le "
                 "périmètre d'un rectangle.",
        "instructions": f"""### Description
Écrivez une fonction `rectangle_stats(width, height)` qui calcule la surface et le périmètre d'un rectangle.

### Consignes
- Surface : `width * height`.
- Périmètre : `2 * (width + height)`.
- Retournez les résultats dans un tuple `(area, perimeter)`.
- Si une dimension est négative, retournez `(0, 0)`.
- Acceptez les nombres entiers et décimaux.
- Utilisez `return`, pas `print()`.

### Exemples
{FENCE}python
rectangle_stats(3, 4)     # (12, 14)
rectangle_stats(2.5, 2)   # (5.0, 9.0)
rectangle_stats(-3, 4)    # (0, 0)
{FENCE}""",
    },
    {
        "titles": ["my math library", "ma bibliothèque mathématique"],
        "marker": "celsius_to_fahrenheit",
        "short": "Créez quatre fonctions réutilisables pour effectuer des opérations mathématiques "
                 "et manipuler des données.",
        "instructions": f"""### Description
Créez quatre fonctions réutilisables pour effectuer des opérations mathématiques et manipuler des données.

### Consignes
1. `celsius_to_fahrenheit(c)` : convertit une température Celsius en Fahrenheit avec la formule `(c * 9/5) + 32`.
2. `is_even(n)` : retourne `True` si le nombre est pair, sinon `False`.
3. `average(numbers)` : calcule la moyenne d'une liste, ou retourne `0` si elle est vide.
4. `count_words(sentence)` : compte le nombre de mots séparés par des espaces.

### Exemples
{FENCE}python
celsius_to_fahrenheit(100)     # 212.0
is_even(4)                     # True
average([1, 2, 3])             # 2.0
count_words("I love Python")   # 3
{FENCE}""",
    },
    {
        "titles": ["multiplication table", "table de multiplication"],
        "marker": "multiplication_table",
        "short": "Écrivez une fonction multiplication_table(n, up_to) qui génère la table de "
                 "multiplication de n à l'aide d'une boucle for.",
        "instructions": f"""### Description
Écrivez une fonction `multiplication_table(n, up_to)` qui génère la table de multiplication de `n` à l'aide d'une boucle `for`.

### Consignes
- Commencez par `n x 1`.
- Terminez par `n x up_to`.
- Retournez les résultats dans une liste de chaînes de caractères.
- Respectez le format `"n x i = résultat"`.
- Si `up_to` est inférieur ou égal à 0, retournez `[]`.

### Exemples
{FENCE}python
multiplication_table(3, 4)
# ["3 x 1 = 3", "3 x 2 = 6", "3 x 3 = 9", "3 x 4 = 12"]

multiplication_table(5, 1)
# ["5 x 1 = 5"]

multiplication_table(3, 0)
# []
{FENCE}

### Remarque importante
Le format doit être exact : un `x` minuscule et une espace de chaque côté de `x` et de `=`.""",
    },
    {
        "titles": ["collatz steps", "nombre d'étapes de collatz"],
        "marker": "collatz_steps",
        "short": "Écrivez une fonction collatz_steps(n) qui compte, avec une boucle while, le nombre "
                 "d'étapes nécessaires pour atteindre 1 selon les règles de Collatz.",
        "instructions": f"""### Description
Écrivez une fonction `collatz_steps(n)` qui utilise une boucle `while` pour compter le nombre d'étapes nécessaires afin d'atteindre 1 en appliquant les règles de Collatz.

### Consignes
- Si le nombre est pair, divisez-le par 2.
- S'il est impair, multipliez-le par 3 et ajoutez 1.
- Arrêtez-vous lorsque le nombre atteint 1.
- Si `n` est inférieur à 1, retournez `-1`.
- Si `n` vaut 1, retournez `0`.

### Exemples
{FENCE}python
collatz_steps(6)   # 8
collatz_steps(1)   # 0
collatz_steps(0)   # -1
{FENCE}

### Remarque importante
Pour 6, la suite est 6 → 3 → 10 → 5 → 16 → 8 → 4 → 2 → 1 : on compte les 8 transformations, pas les 9 nombres.""",
    },
    {
        "titles": ["student analyzer", "analyse des résultats des étudiants"],
        "marker": "analyze_students",
        "short": "Écrivez une fonction analyze_students(students) qui analyse les notes d'une liste "
                 "d'étudiants et retourne leurs moyennes, leurs résultats et les statistiques de la classe.",
        "instructions": f"""### Description
Écrivez une fonction `analyze_students(students)` qui analyse les notes d'une liste d'étudiants et retourne un dictionnaire contenant leurs moyennes, leurs résultats et les statistiques de la classe.

Chaque étudiant est un dictionnaire contenant son nom (`name`) et ses notes (`scores`).

### Consignes
Le dictionnaire retourné doit contenir les sept clés suivantes :

| Clé | Contenu |
|---|---|
| `count` | Nombre total d'étudiants. |
| `averages` | Moyenne de chaque étudiant, arrondie à deux décimales. |
| `grades` | Note alphabétique de chaque étudiant. |
| `top_student` | Étudiant ayant la meilleure moyenne. |
| `class_average` | Moyenne générale de la classe. |
| `passed` | Étudiants ayant une moyenne supérieure ou égale à 60, triés alphabétiquement. |
| `failed` | Étudiants ayant une moyenne inférieure à 60, triés alphabétiquement. |

Barème des notes :

| Moyenne | Note |
|---|---|
| 90 et plus | `A` |
| 80 à 89 | `B` |
| 70 à 79 | `C` |
| 60 à 69 | `D` |
| Moins de 60 | `F` |

### Exemples
{FENCE}python
students = [
    {{"name": "Ana", "scores": [90, 85, 100]}},
    {{"name": "Bob", "scores": [50, 60, 41]}},
]
analyze_students(students)
{FENCE}

Résultat attendu :

{FENCE}python
{{
    "count": 2,
    "averages": {{"Ana": 91.67, "Bob": 50.33}},
    "grades": {{"Ana": "A", "Bob": "F"}},
    "top_student": "Ana",
    "class_average": 71.0,
    "passed": ["Ana"],
    "failed": ["Bob"],
}}
{FENCE}

### Remarque importante
- Un étudiant sans note a une moyenne de `0`.
- En cas d'égalité pour la meilleure moyenne, retenez le premier étudiant de la liste.
- Si la liste est vide, retournez `count: 0`, des dictionnaires et des listes vides, `top_student: None` et `class_average: 0`.""",
    },
]


def _match(title: str, haystack: str) -> list[dict[str, object]]:
    t = title.casefold()
    by_title = [s for s in SPECS if any(alias in t for alias in s["titles"])]  # type: ignore[attr-defined]
    if by_title:
        return by_title
    return [s for s in SPECS if re.search(rf"\b{re.escape(str(s['marker']))}\b", haystack)]


def forwards(apps, schema_editor):  # type: ignore[no-untyped-def]
    Exercise = apps.get_model("exercises", "Exercise")
    TestFile = apps.get_model("exercises", "TestFile")
    updated = 0
    for ex in Exercise.objects.filter(deleted_at__isnull=True):
        tests = "\n".join(TestFile.objects.filter(exercise_id=ex.id).values_list("content", flat=True))
        matches = _match(ex.title, "\n".join([ex.starter_code, ex.solution_code, tests]))
        if len(matches) != 1:
            continue
        spec = matches[0]
        Exercise.objects.filter(pk=ex.pk).update(
            short_description=spec["short"], instructions=spec["instructions"],
            version=F("version") + 1, updated_at=timezone.now(),
        )
        updated += 1
    if updated:
        print(f"\n  Descriptions françaises : {updated} exercice(s) mis à jour.")


class Migration(migrations.Migration):

    dependencies = [
        ("exercises", "0002_soft_delete_and_requests"),
    ]

    operations = [
        migrations.RunPython(forwards, migrations.RunPython.noop),
    ]
