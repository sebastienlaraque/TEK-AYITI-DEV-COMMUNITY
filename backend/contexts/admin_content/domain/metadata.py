"""Métadonnées d'un exercice (titre, description, consignes, difficulté, indices) générées à partir de ses fichiers.

Règles :
- contexte MINIMAL : tests (prioritaires, intégraux tant que le budget le permet), signatures et docstrings
  du code de départ et de la solution (jamais leur corps), extrait de l'énoncé ; rien d'autre ;
- empreinte du contexte : un exercice inchangé n'est jamais régénéré (cache) ;
- contrôles avant enregistrement : difficulté valide, consignes présentes, fonctions des tests mentionnées,
  indices qui ne recopient pas la solution.
Aucune dépendance à un framework ni à un fournisseur d'IA.
"""

import ast
import hashlib
import posixpath
import re
from dataclasses import dataclass, field
from typing import Any

PROMPT_VERSION = "1"  # à incrémenter si le prompt ou le schéma changent : invalide le cache
MAX_CONTEXT_CHARS = 14_000  # ≈ 4 000 tokens : largement suffisant pour un exercice
MAX_TEST_CHARS = 6_000  # par fichier de test
MAX_README_CHARS = 2_500
DIFFICULTIES = ("BEGINNER", "INTERMEDIATE", "ADVANCED")
TO_APP_DIFFICULTY = {"BEGINNER": "easy", "INTERMEDIATE": "medium", "ADVANCED": "hard"}

_SKIP_DIR = re.compile(r"(^|/)(__pycache__|\.git|\.venv|venv|env|node_modules|\.idea|\.vscode|dist|build)(/|$)")
_TEST = re.compile(r"(^|/)(tests?/|test_[^/]*\.py$|[^/]*_test\.py$)")
_README = re.compile(r"(^|/)(readme|enonce|énoncé|consignes?|sujet|instructions?)[^/]*\.(md|txt|rst)$", re.I)
_HIDDEN = re.compile(r"hidden|cache|secret|prive|private", re.I)
_SOLUTION = re.compile(r"(^|/)(solutions?|corrige|correction|reference)[^/]*(\.py$|/)", re.I)


@dataclass(frozen=True)
class MetadataContext:
    text: str
    fingerprint: str
    tests: list[str]  # contenu des tests retenus (pour les contrôles)
    hidden_tests: list[str]
    expected_names: list[str]  # fonctions / classes attendues, déduites des tests
    truncated: bool
    files_used: list[str]


@dataclass
class Metadata:
    title: str
    description: str
    instructions: list[str]
    difficulty: str
    hints: list[str]
    missing: list[str] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return {"title": self.title, "description": self.description, "instructions": self.instructions,
                "difficulty": self.difficulty, "hints": self.hints, "missing": self.missing}


# JSON Schema imposé au modèle (structured outputs) : le modèle ne peut pas répondre autre chose.
OUTPUT_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "title": {"type": "string"},
        "description": {"type": "string"},
        "instructions": {"type": "array", "items": {"type": "string"}},
        "difficulty": {"type": "string", "enum": list(DIFFICULTIES)},
        "hints": {"type": "array", "items": {"type": "string"}},
        "missing": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["title", "description", "instructions", "difficulty", "hints", "missing"],
    "additionalProperties": False,
}


def _signatures(code: str) -> str:
    """Signatures, docstrings et classes uniquement : le corps (la solution) n'est jamais transmis."""
    try:
        tree = ast.parse(code)
    except SyntaxError:
        return ""
    out: list[str] = []

    def visit(nodes: list[ast.stmt], indent: str) -> None:
        for n in nodes:
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
                args = ast.unparse(n.args)
                ret = f" -> {ast.unparse(n.returns)}" if n.returns else ""
                out.append(f"{indent}def {n.name}({args}){ret}: ...")
                doc = ast.get_docstring(n)
                if doc:
                    out.append(f'{indent}    """{doc.strip()[:300]}"""')
            elif isinstance(n, ast.ClassDef):
                bases = ", ".join(ast.unparse(b) for b in n.bases)
                out.append(f"{indent}class {n.name}({bases}):" if bases else f"{indent}class {n.name}:")
                visit(n.body, indent + "    ")
    visit(tree.body, "")
    return "\n".join(out)


def expected_names(test_sources: list[str]) -> list[str]:
    """Noms importés depuis le module de l'étudiant (from calculator import calculate_total -> calculate_total)."""
    names: list[str] = []
    for src in test_sources:
        try:
            tree = ast.parse(src)
        except SyntaxError:
            continue
        for n in ast.walk(tree):
            if isinstance(n, ast.ImportFrom) and n.module and n.module.split(".")[0] not in ("pytest", "unittest"):
                names += [a.name for a in n.names if a.name != "*" and not a.name.startswith("_")]
    return list(dict.fromkeys(names))


def build_context(files: dict[str, str]) -> MetadataContext:
    """Sélectionne le strict nécessaire, dans l'ordre de priorité : tests, signatures, énoncé."""
    usable = {p: c for p, c in files.items() if not _SKIP_DIR.search(p) and "\x00" not in c}
    tests = sorted(p for p in usable if p.endswith(".py") and _TEST.search(p))
    readmes = sorted(p for p in usable if _README.search(posixpath.basename(p)) or _README.search(p))
    others = sorted(p for p in usable if p.endswith(".py") and p not in tests and posixpath.basename(p) != "conftest.py")

    parts: list[str] = []
    used: list[str] = []
    truncated = False
    budget = MAX_CONTEXT_CHARS

    def add(header: str, body: str, path: str, limit: int) -> None:
        nonlocal budget, truncated
        if budget <= 200 or not body.strip():
            truncated = truncated or bool(body.strip())
            return
        cut = min(limit, budget - len(header) - 20)
        if len(body) > cut:
            body, truncated = body[:cut] + "\n# [… tronqué]", True
        parts.append(f"{header}\n{body}")
        used.append(path)
        budget -= len(header) + len(body)

    test_sources = [usable[p] for p in tests]
    hidden_sources = [usable[p] for p in tests if _HIDDEN.search(p)]
    for p in tests:
        hidden = bool(_HIDDEN.search(p))
        add(f"### TEST {'CACHÉ ' if hidden else ''}: {p}", usable[p].strip(), p, MAX_TEST_CHARS)
    for p in others:
        kind = "SOLUTION (signatures seulement)" if _SOLUTION.search(p) else "CODE (signatures seulement)"
        add(f"### {kind} : {p}", _signatures(usable[p]), p, 2_000)
    for p in readmes:
        add(f"### ÉNONCÉ : {p}", usable[p].strip(), p, MAX_README_CHARS)

    text = "\n\n".join(parts)
    digest = hashlib.sha256(f"{PROMPT_VERSION}\n{text}".encode()).hexdigest()
    return MetadataContext(text=text, fingerprint=digest, tests=test_sources, hidden_tests=hidden_sources,
                           expected_names=expected_names(test_sources),
                           truncated=truncated, files_used=used)


def parse(raw: dict[str, Any]) -> Metadata:
    def strings(v: Any, limit: int, n: int) -> list[str]:
        return [str(x).strip()[:limit] for x in (v or []) if str(x).strip()][:n]
    difficulty = str(raw.get("difficulty", "")).upper()
    return Metadata(
        title=str(raw.get("title", "")).strip()[:200],
        description=str(raw.get("description", "")).strip()[:300],
        instructions=strings(raw.get("instructions"), 500, 15),
        difficulty=difficulty if difficulty in DIFFICULTIES else "BEGINNER",
        hints=strings(raw.get("hints"), 300, 5),
        missing=strings(raw.get("missing"), 300, 10),
    )


def hidden_expected_values(hidden_tests: list[str]) -> set[str]:
    """Valeurs littérales attendues par les tests cachés (assert f(x) == 42 -> « 42 »), hors valeurs triviales."""
    values: set[str] = set()
    for src in hidden_tests:
        try:
            tree = ast.parse(src)
        except SyntaxError:
            continue
        for n in ast.walk(tree):
            if isinstance(n, ast.Constant) and not isinstance(n.value, bool) and isinstance(n.value, (int, float, str)):
                v = str(n.value).strip()
                if len(v) >= 2 and v not in ("10", "100") and not v.startswith(("test", "Test")) and " " not in v:
                    values.add(v)
    return values


def expected_outputs(public_tests: list[str], limit: int = 8) -> list[str]:
    """Sorties attendues lues dans les tests VISIBLES, sans IA : « calculate_total(100, 2) → 200 ».

    Seules les comparaisons d'égalité explicites sont retenues ; rien n'est déduit ni inventé.
    """
    out: list[str] = []
    for src in public_tests:
        try:
            tree = ast.parse(src)
        except SyntaxError:
            continue
        for n in ast.walk(tree):
            pair: tuple[ast.expr, ast.expr] | None = None
            if isinstance(n, ast.Assert) and isinstance(n.test, ast.Compare) and len(n.test.ops) == 1 \
                    and isinstance(n.test.ops[0], ast.Eq):
                pair = (n.test.left, n.test.comparators[0])
            elif isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and len(n.args) >= 2 \
                    and n.func.attr in ("assertEqual", "assertAlmostEqual"):
                pair = (n.args[0], n.args[1])
            if pair and isinstance(pair[0], ast.Call) and not isinstance(pair[1], ast.Call):
                line = f"{ast.unparse(pair[0])} → {ast.unparse(pair[1])}"
                if len(line) <= 160 and line not in out:
                    out.append(line)
            if len(out) >= limit:
                return out
    return out


def _code_lines(source: str) -> set[str]:
    return {ln.strip() for ln in source.splitlines() if len(ln.strip()) >= 12 and not ln.strip().startswith("#")}


def review(meta: Metadata, ctx: MetadataContext, solution_code: str = "") -> list[str]:
    """Contrôles avant enregistrement ; renvoie des avertissements lisibles (le professeur décide)."""
    warnings: list[str] = []
    if len(meta.title) < 3:
        warnings.append("Titre absent ou trop court.")
    if not meta.instructions:
        warnings.append("Aucune consigne : à compléter.")
    text = " ".join([meta.title, meta.description, *meta.instructions])
    for name in ctx.expected_names:
        if name not in text:
            warnings.append(f"« {name} », appelé par les tests, n'apparaît pas dans les consignes.")
    sol = _code_lines(solution_code)
    for i, hint in enumerate(meta.hints, 1):
        if "return " in hint and re.search(r"return\s+\S+[^.]*[+\-*/%]", hint):
            warnings.append(f"L'indice {i} semble donner le calcul de la solution.")
        if any(line in hint for line in sol):
            warnings.append(f"L'indice {i} recopie une ligne de la solution.")
    shown = " ".join([text, *meta.hints])
    for value in sorted(hidden_expected_values(ctx.hidden_tests)):
        if re.search(rf"(?<![\w.]){re.escape(value)}(?![\w.])", shown):
            warnings.append(f"La valeur « {value} » d'un test caché apparaît dans le texte montré à l'étudiant.")
    if ctx.truncated:
        warnings.append("Fichiers très longs : une partie n'a pas été analysée.")
    return warnings


def instructions_text(meta: Metadata) -> str:
    return "\n".join(f"{i}. {s}" for i, s in enumerate(meta.instructions, 1))
