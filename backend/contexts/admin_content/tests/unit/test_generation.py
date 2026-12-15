from pathlib import Path

import pytest

from contexts.admin_content.domain import generator, importer, testtools

DEMO = Path(__file__).resolve().parents[5] / "examples" / "demo-import"


def demo_files() -> list[dict[str, str]]:
    return [{"path": p.relative_to(DEMO).as_posix(), "content": p.read_text(encoding="utf-8")}
            for p in DEMO.rglob("*") if p.is_file()]


def test_generate_from_one_test_file() -> None:
    g = generator.generate("from calculator import calculate_total\n\ndef test_a():\n    assert calculate_total(100, 2) == 200\n",
                           "test_prix_total.py")
    assert g.student_filename == "calculator.py" and "calculate_total" in g.starter_code
    assert g.test_count == 1 and g.instructions.startswith("1.")
    assert testtools.validate_starter(g.starter_code) is None


def test_generate_hidden_never_copies_values() -> None:
    g = generator.generate("from m import f\n\ndef test_a():\n    assert f(12345) == 67890\n", "test_x.py", hidden=True)
    assert "67890" not in g.instructions and "67890" not in g.description


def test_generate_empty_file_needs_review() -> None:
    assert generator.generate("", "test_vide.py").needs_review


def test_build_plan_on_demo_folder() -> None:
    plan = importer.build_plan(importer.collect(demo_files()))
    titles = {e["student_filename"] for e in plan["exercises"]}
    assert "calculator.py" in titles and len(plan["exercises"]) >= 5
    hidden = [t for e in plan["exercises"] for t in e["tests"] if t["visibility"] == "hidden"]
    assert hidden, "le dossier tests/hidden doit produire des tests cachés"
    assert "Python 1" in plan["folders"]


def test_collect_rejects_path_traversal_and_empty() -> None:
    with pytest.raises(importer.ImportErrorUser):
        importer.collect([{"path": "../../etc/passwd.py", "content": "x"}])
    with pytest.raises(importer.ImportErrorUser):
        importer.collect(zip_base64="pas-un-zip")


def _zip(files: dict[str, str]) -> str:
    import base64
    import io
    import zipfile
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for name, content in files.items():
            z.writestr(name, content)
    return base64.b64encode(buf.getvalue()).decode()


def test_plan_reads_statement_solution_and_metadata_from_zip() -> None:
    files = {
        "Cours/Ex1/README.md": "# Somme de deux nombres\n\nAdditionner deux entiers.\n\nDifficulté : moyen\n"
                               "Tentatives : 5\n\n## Consigne\n\nÉcris `somme(a, b)`.\n",
        "Cours/Ex1/test_somme.py": "from somme import somme\n\ndef test_a():\n    assert somme(1, 2) == 3\n",
        "Cours/Ex1/tests/hidden/test_cache.py": "from somme import somme\n\ndef test_b():\n    assert somme(-1, 1) == 0\n",
        "Cours/Ex1/solution.py": "def somme(a, b):\n    \"\"\"Renvoie a + b.\"\"\"\n    return a + b\n",
        "Cours/Ex1/__pycache__/x.py": "ignoré",
        "Cours/Ex2/exercise.json": '{"title": "Parité", "difficulty": "difficile", "max_attempts": 2}',
        "Cours/Ex2/test_parite.py": "from parite import est_pair\n\ndef test_a():\n    assert est_pair(2)\n",
        "Cours/Ex2/parite.py": "def est_pair(n):\n    pass\n",
        "image.png": "binaire",
    }
    plan = importer.build_plan(importer.collect(zip_base64=_zip(files)))
    ex1 = next(e for e in plan["exercises"] if e["student_filename"] == "somme.py")
    assert ex1["title"] == "Somme de deux nombres" and ex1["difficulty"] == "medium" and ex1["max_attempts"] == 5
    assert "somme(a, b)" in ex1["instructions"] and ex1["solution_code"].strip().endswith("return a + b")
    assert "return a + b" not in ex1["starter_code"] and "def somme" in ex1["starter_code"]
    assert {t["visibility"] for t in ex1["tests"]} == {"public", "hidden"}
    ex2 = next(e for e in plan["exercises"] if e["student_filename"] == "parite.py")
    assert ex2["title"] == "Parité" and ex2["difficulty"] == "hard" and ex2["max_attempts"] == 2
    assert ex2["starter_code"].startswith("def est_pair")
    assert plan["folders"] == ["Cours"]


def test_plan_without_tests_is_rejected() -> None:
    with pytest.raises(importer.ImportErrorUser):
        importer.build_plan(importer.collect([{"path": "a/readme.md", "content": "# Rien"}]))


def test_skeleton_from_solution_keeps_signatures_only() -> None:
    code = importer.skeleton_from_solution(
        "class Compte:\n    def __init__(self, solde=0):\n        self.solde = solde\n\n"
        "    def deposer(self, x):\n        self.solde += x\n")
    assert "class Compte" in code and "def deposer(self, x)" in code and "self.solde += x" not in code
    assert importer.is_skeleton("def f():\n    pass\n") and not importer.is_skeleton("def f():\n    return 1\n")


def test_damaged_zip_is_a_clear_error_not_a_server_error() -> None:
    import base64
    raw = bytearray(base64.b64decode(_zip({"ex/solution.py": "def f():\n    return 42\n" * 20})))
    raw[raw.index(b"return 42")] ^= 0xFF  # contenu abîmé : le CRC ne correspond plus
    with pytest.raises(importer.ImportErrorUser):
        importer.collect(zip_base64=base64.b64encode(bytes(raw)).decode())
