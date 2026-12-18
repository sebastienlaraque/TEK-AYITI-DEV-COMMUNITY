"""Notation et vues de résultats (reprises de l'ancien projet : services/scoring.py et services/execution.py)."""

import builtins
from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

STATUS_MESSAGES = {
    "compile_error": "Erreur de compilation : votre code contient une erreur de syntaxe.",
    "runtime_error": "Erreur d'exécution : votre code a planté.",
    "timeout": "Temps limite dépassé : boucle infinie ?",
    "memory_limit": "Mémoire dépassée : votre programme consomme trop de mémoire.",
    "infrastructure_error": "Le service d'exécution est indisponible. Aucune tentative n'a été consommée.",
}

HINTS = {
    "returned_none": "Votre fonction renvoie `None` : avez-vous oublié `return` ?",
    "missing_name": "Un nom attendu (fonction, classe) est introuvable : vérifiez les noms dans votre fichier.",
    "arity": "Le nombre de paramètres de votre fonction ne correspond pas à ce qui est attendu.",
    "assertion": "Certains cas ne donnent pas le résultat attendu : pensez aux cas limites.",
}

# Noms d'exceptions que l'on peut montrer à l'étudiant pour un test caché. Le nom vient du code de l'étudiant :
# une classe d'exception créée à la volée (type("Fuite_41_1", (Exception,), {})) ferait sortir les valeurs
# du test caché par l'indice. Seules les exceptions intégrées à Python sont donc nommées.
BUILTIN_EXCEPTIONS = frozenset(
    name for name, obj in vars(builtins).items() if isinstance(obj, type) and issubclass(obj, BaseException)
)


def _safe_exception_name(name: object) -> str:
    return name if isinstance(name, str) and name in BUILTIN_EXCEPTIONS else "Exception"


@dataclass
class FileResult:
    test_file_id: str
    name: str
    visibility: str
    weight: int
    teacher_message: str
    status: str
    passed: int
    failed: int
    errors: int
    tests: list[dict[str, Any]] = field(default_factory=list)
    detail: str = ""
    stdout: str = ""

    @property
    def total(self) -> int:
        return self.passed + self.failed + self.errors

    def fraction(self) -> Decimal:
        if self.status != "completed" or self.total == 0:
            return Decimal(0)
        return Decimal(self.passed) / Decimal(self.total)


@dataclass
class ExecutionResult:
    status: str
    detail: str
    files: list[FileResult]

    def score(self) -> int:
        """Moyenne des fichiers pondérée par leur poids, en %, arrondie à l'entier le plus proche."""
        total_weight = sum(f.weight for f in self.files)
        if total_weight == 0:
            return 0
        acc = sum((Decimal(f.weight) * f.fraction() for f in self.files), Decimal(0))
        return int((acc * 100 / Decimal(total_weight)).quantize(Decimal(1), rounding=ROUND_HALF_UP))

    def counts(self) -> tuple[int, int]:
        passed = sum(f.passed for f in self.files)
        return passed, sum(f.total for f in self.files)

    def snapshot(self) -> dict[str, Any]:
        """Instantané figé stocké avec la soumission (vue complète réservée aux mentors et admins)."""
        return {
            "status": self.status,
            "detail": self.detail,
            "files": [f.__dict__ for f in self.files],
        }

    @classmethod
    def from_snapshot(cls, data: dict[str, Any]) -> "ExecutionResult":
        return cls(status=str(data.get("status", "completed")), detail=str(data.get("detail", "")),
                   files=[FileResult(**f) for f in data.get("files", [])])


def score_message(score: int) -> str:
    if score >= 100:
        return "Bravo, tous les tests sont réussis !"
    if score >= 60:
        return "Presque ! Certains tests échouent encore."
    return "Courage ! Relisez la consigne et les messages des tests qui échouent."


def _hint_texts(files: list[FileResult]) -> list[str]:
    """Indices généraux pour les tests cachés : jamais de valeur testée ni de message Python brut."""
    out: list[str] = []
    for f in files:
        for row in f.tests:
            hint = row.get("hint")
            if not hint or row.get("outcome") == "passed":
                continue
            text = (f"Votre code a levé une exception `{_safe_exception_name(hint.get('type'))}` pendant l'exécution."
                    if hint.get("code") == "exception" else HINTS.get(str(hint.get("code")), ""))
            if text and text not in out:
                out.append(text)
    return out


def student_view(result: ExecutionResult, score: int | None) -> dict[str, Any]:
    """Vue étudiante : tests visibles détaillés ; tests cachés réduits à un décompte et à des indices."""
    public = [f for f in result.files if f.visibility == "public"]
    hidden = [f for f in result.files if f.visibility == "hidden"]
    view: dict[str, Any] = {
        "status": result.status,
        "score": score,
        "message": score_message(score) if score is not None and result.status != "infrastructure_error" else None,
        "error": None,
        "public": [
            {"name": f.name, "teacher_message": f.teacher_message, "stdout": f.stdout,
             "tests": [{"name": r.get("name"), "outcome": r.get("outcome"), "message": r.get("message", "")} for r in f.tests]}
            for f in public
        ],
        "hidden": None,
        "hints": [],
    }
    if result.status in STATUS_MESSAGES:
        detail = result.detail if result.status in ("compile_error", "runtime_error") else ""
        view["error"] = {"type": result.status, "message": STATUS_MESSAGES[result.status], "detail": detail}
    if hidden:
        view["hidden"] = {"passed": sum(f.passed for f in hidden), "total": sum(f.total for f in hidden)}
        view["hints"] = _hint_texts(hidden)
    return view
