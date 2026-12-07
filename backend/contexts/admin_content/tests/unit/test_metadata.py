from uuid import uuid4

import pytest

from contexts.admin_content.application.use_cases import ExerciseMetadata
from contexts.admin_content.domain import metadata
from contexts.admin_content.domain.ports import MetadataModelError, ModelAnswer
from shared.domain.actor import Actor
from shared.domain.errors import PermissionDenied, ValidationError

TEST = "from calculator import calculate_total\n\ndef test_a():\n    assert calculate_total(100, 2) == 200\n"
HIDDEN = "from calculator import calculate_total\n\ndef test_b():\n    assert calculate_total(9.99, 3) == 29.97\n"
SOLUTION = "def calculate_total(price, quantity):\n    \"\"\"Prix total.\"\"\"\n    return round(price * quantity, 2)\n"
FILES = {
    "ex/test_calc.py": TEST,
    "ex/tests/hidden/test_cache.py": HIDDEN,
    "ex/solution.py": SOLUTION,
    "ex/README.md": "# Prix total\n\nCalculer le prix d'un achat.",
    "ex/.venv/lib/site.py": "x = 1\n" * 5000,
    "ex/__pycache__/calc.py": "junk",
}
GOOD = {"title": "Calculer le prix total", "description": "Écrire calculate_total.",
        "instructions": ["Crée calculator.py.", "Écris calculate_total(price, quantity)."],
        "difficulty": "BEGINNER", "hints": ["Pense à la multiplication.", "N'oublie pas de renvoyer le résultat."],
        "missing": []}
STAFF = Actor(uuid4(), "mentor")


def test_context_is_minimal_and_never_contains_solution_bodies() -> None:
    ctx = metadata.build_context(FILES)
    assert "TEST CACHÉ" in ctx.text and "calculate_total(100, 2)" in ctx.text
    assert "def calculate_total(price, quantity): ..." in ctx.text and "return round" not in ctx.text
    assert ".venv" not in ctx.text and "junk" not in ctx.text
    assert ctx.expected_names == ["calculate_total"] and len(ctx.hidden_tests) == 1
    assert len(ctx.text) < 1500 and not ctx.truncated
    assert metadata.build_context(dict(FILES)).fingerprint == ctx.fingerprint  # stable -> cache


def test_context_is_bounded() -> None:
    big = {f"t/test_{i}.py": f"def test_{i}():\n    assert True\n" + "# x\n" * 3000 for i in range(10)}
    ctx = metadata.build_context(big)
    assert ctx.truncated and len(ctx.text) <= metadata.MAX_CONTEXT_CHARS + 200


def test_parse_normalizes_and_review_flags_problems() -> None:
    meta = metadata.parse({**GOOD, "difficulty": "expert", "hints": ["a"] * 9})
    assert meta.difficulty == "BEGINNER" and len(meta.hints) == 5
    ctx = metadata.build_context(FILES)
    assert metadata.review(metadata.parse(GOOD), ctx, SOLUTION) == []
    bad = metadata.parse({**GOOD, "description": "Un calcul.", "instructions": ["Écris une fonction."],
                          "hints": ["return round(price * quantity, 2)", "Le résultat attendu est 29.97"]})
    warnings = " | ".join(metadata.review(bad, ctx, SOLUTION))
    assert "calculate_total" in warnings and "recopie une ligne" in warnings and "29.97" in warnings


class FakeModel:
    def __init__(self, ok: bool = True, available: bool = True) -> None:
        self.ok, self._available, self.calls = ok, available, 0

    def available(self) -> bool:
        return self._available

    def generate(self, context: str) -> ModelAnswer:
        self.calls += 1
        if not self.ok:
            raise MetadataModelError("quota atteint")
        return ModelAnswer(data=GOOD, model="fake", input_tokens=len(context) // 4, output_tokens=120)


class MemCache:
    def __init__(self) -> None:
        self.rows: dict[str, dict] = {}

    def get(self, fp):  # type: ignore[no-untyped-def]
        return self.rows.get(fp)

    def put(self, fp, payload, **_):  # type: ignore[no-untyped-def]
        self.rows[fp] = payload


def test_one_model_call_per_content_then_cache() -> None:
    model, cache = FakeModel(), MemCache()
    uc = ExerciseMetadata(model, cache)
    first = uc.generate(STAFF, FILES, solution_code=SOLUTION)
    second = uc.generate(STAFF, FILES, solution_code=SOLUTION)
    assert (first["source"], second["source"], model.calls) == ("ai", "cache", 1)
    assert first["app_difficulty"] == "easy" and first["metadata"]["title"] == "Calculer le prix total"
    uc.generate(STAFF, FILES, force=True)  # nouvel essai explicite seulement
    assert model.calls == 2


def test_expected_outputs_are_local_and_exclude_hidden_tests() -> None:
    r = ExerciseMetadata(FakeModel(), MemCache()).generate(STAFF, FILES)
    assert r["metadata"]["expected_outputs"] == ["calculate_total(100, 2) → 200"]  # 29.97 (caché) absent
    unittest_src = ("import unittest\nfrom m import f\n\nclass T(unittest.TestCase):\n"
                    "    def test(self):\n        self.assertEqual(f('a'), 'A')\n")
    assert metadata.expected_outputs([unittest_src]) == ["f('a') → 'A'"]


def test_fallbacks_without_key_or_on_failure() -> None:
    no_key = ExerciseMetadata(FakeModel(available=False), MemCache()).generate(STAFF, FILES)
    assert no_key["source"] == "rules" and no_key["metadata"]["instructions"]
    cache = MemCache()
    failing = ExerciseMetadata(FakeModel(ok=False), cache).generate(STAFF, FILES)
    assert failing["source"] == "rules" and "quota" in " ".join(failing["metadata"]["missing"])
    assert cache.rows == {}  # un échec n'est pas mis en cache


def test_rules() -> None:
    with pytest.raises(PermissionDenied):
        ExerciseMetadata(FakeModel(), MemCache()).generate(Actor(uuid4(), "student"), FILES)
    with pytest.raises(ValidationError):
        ExerciseMetadata(FakeModel(), MemCache()).generate(STAFF, {"README.md": "# rien"})
