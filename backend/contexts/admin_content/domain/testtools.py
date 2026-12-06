# Repris de l'ancien projet tek-ayiti (services/testtools.py) : analyse statique des fichiers de test, sans exécution.
"""Aides à la création des tests (FR-030 à FR-036) : analyse, détection du fichier, code de départ, modèles."""
import ast
import sys
from typing import TypedDict

_STDLIB = set(getattr(sys, "stdlib_module_names", ())) | {"pytest", "unittest"}


class TestAnalysis(dict):
    __test__ = False


def _is_testcase(cls: ast.ClassDef) -> bool:
    return any(
        (isinstance(b, ast.Name) and b.id == "TestCase") or (isinstance(b, ast.Attribute) and b.attr == "TestCase")
        for b in cls.bases
    )


class Analysis(TypedDict):
    format: str | None
    test_count: int
    student_module: str | None
    student_filename: str | None
    errors: list[str]
    warnings: list[str]


def analyze(content: str) -> Analysis:
    """Renvoie {format, test_count, student_module, student_filename, errors[], warnings[]}."""
    out: Analysis = {"format": None, "test_count": 0, "student_module": None, "student_filename": None, "errors": [], "warnings": []}
    if not content.strip():
        out["errors"].append("Le fichier de test est vide : il doit contenir au moins un test.")
        return out
    try:
        tree = ast.parse(content)
    except SyntaxError as e:
        out["errors"].append(f"Erreur de syntaxe dans le fichier de test (ligne {e.lineno}) : {e.msg}.")
        return out

    unit = pyt = 0
    for node in tree.body:
        if isinstance(node, ast.ClassDef):
            methods = [n for n in node.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name.startswith("test")]
            if _is_testcase(node):
                unit += len(methods)
            elif node.name.startswith("Test"):
                pyt += len(methods)
        elif isinstance(node, ast.FunctionDef) and node.name.startswith("test"):
            pyt += 1
    asserts = sum(1 for n in tree.body if isinstance(n, ast.Assert))
    if unit:
        out["format"] = "unittest"
        out["test_count"] = unit + pyt
    elif pyt:
        out["format"] = "pytest"
        out["test_count"] = pyt
    elif asserts:
        out["format"] = "assert"
        out["test_count"] = asserts
    else:
        out["errors"].append(
            "Ce fichier ne contient aucun test. Utilise unittest (classe TestCase), des fonctions test_… avec assert, ou des assert simples."
        )

    # Module de l'étudiant : premier import qui n'est ni de la bibliothèque standard ni pytest/unittest
    mods: list[str] = []
    for any_node in ast.walk(tree):
        if isinstance(any_node, ast.ImportFrom) and any_node.module and any_node.level == 0:
            mods.append(any_node.module.split(".")[0])
        elif isinstance(any_node, ast.Import):
            mods += [a.name.split(".")[0] for a in any_node.names]
    local = [m for m in dict.fromkeys(mods) if m not in _STDLIB]
    if local:
        out["student_module"] = local[0]
        out["student_filename"] = f"{local[0]}.py"
        if len(local) > 1:
            out["warnings"].append(f"Plusieurs modules locaux importés ({', '.join(local)}) : seul « {local[0]}.py » est proposé.")
    else:
        out["warnings"].append("Aucun import du fichier de l'étudiant détecté : vérifie que le test appelle bien son code.")
    return out


def generate_starter(contents: list[str], module: str | None = None) -> str:
    """Squelette `def f(...): pass` sans AUCUNE valeur testée (FR-034, BR-020)."""
    sigs: dict[str, tuple[int, set[str]]] = {}
    for content in contents:
        try:
            tree = ast.parse(content)
        except SyntaxError:
            continue
        imported: set[str] = set()
        aliases: set[str] = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module and node.module.split(".")[0] not in _STDLIB:
                if module is None or node.module.split(".")[0] == module:
                    imported |= {a.name for a in node.names if a.name != "*"}
            elif isinstance(node, ast.Import):
                for a in node.names:
                    if a.name.split(".")[0] not in _STDLIB and (module is None or a.name.split(".")[0] == module):
                        aliases.add(a.asname or a.name.split(".")[0])
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            name = None
            if isinstance(node.func, ast.Name) and node.func.id in imported:
                name = node.func.id
            elif isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Name) and node.func.value.id in aliases:
                name = node.func.attr
            if name:
                n_pos, kws = sigs.get(name, (0, set()))
                sigs[name] = (max(n_pos, len(node.args)), kws | {k.arg for k in node.keywords if k.arg})
        for name in imported:
            sigs.setdefault(name, (0, set()))
    lines = []
    for name, (n_pos, kws) in sigs.items():
        params = [f"arg{i + 1}" for i in range(n_pos)] + sorted(kws)
        lines.append(f"def {name}({', '.join(params)}):\n    # TODO : écris ton code ici\n    pass\n")
    return "\n\n".join(lines) if lines else "# Écris ton code ici\n"


def validate_starter(code: str) -> str | None:
    """FR-036 : refuse un code de départ qui ne peut pas fonctionner côté étudiant."""
    try:
        ast.parse(code)
    except SyntaxError as e:
        return f"Le code de départ contient une erreur de syntaxe (ligne {e.lineno}) : {e.msg}."
    return None


TEMPLATES = {
    "unittest": {
        "label": "unittest (classe TestCase)",
        "content": (
            "import unittest\n"
            "from calculator import calculate_total\n\n\n"
            "class TestCalculateTotal(unittest.TestCase):\n"
            "    def test_basique(self):\n"
            "        self.assertEqual(calculate_total(100, 2), 200, \"calculate_total(100, 2) doit renvoyer 200\")\n"
        ),
    },
    "pytest": {
        "label": "pytest (fonctions test_…)",
        "content": (
            "from calculator import calculate_total\n\n\n"
            "def test_basique():\n"
            "    assert calculate_total(100, 2) == 200, \"calculate_total(100, 2) doit renvoyer 200\"\n"
        ),
    },
    "assert": {
        "label": "assert simples",
        "content": (
            "from calculator import calculate_total\n\n"
            "assert calculate_total(100, 2) == 200, \"calculate_total(100, 2) doit renvoyer 200\"\n"
        ),
    },
}
