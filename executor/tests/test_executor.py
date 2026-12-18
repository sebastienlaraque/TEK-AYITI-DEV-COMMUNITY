"""Le bac à sable réel : bonne réponse, mauvaise réponse, boucle infinie, accès interdit."""

from tek_executor import sandbox

TEST = '''from calc import double

def test_two():
    assert double(2) == 4

def test_neg():
    assert double(-3) == -6
'''


def run(code: str) -> dict:
    sandbox.detect_sandbox()
    return sandbox.execute_local({
        "language": "python", "student_filename": "calc.py", "student_code": code,
        "test_files": [{"id": "t1", "content": TEST, "weight": 1, "visibility": "hidden"}],
        "limits": {"time_seconds": 3, "memory_mb": 256, "max_output_bytes": 65536},
    })


def test_correct_solution_passes() -> None:
    r = run("def double(x):\n    return x * 2\n")
    assert r["status"] == "completed"
    assert r["results"][0]["passed"] == 2


def test_wrong_solution_fails() -> None:
    r = run("def double(x):\n    return x + 2\n")
    assert r["results"][0]["passed"] == 1 and r["results"][0]["failed"] == 1


def test_infinite_loop_times_out() -> None:
    r = run("def double(x):\n    while True:\n        pass\n")
    assert r["results"][0]["status"] == "timeout"


def test_syntax_error_is_reported() -> None:
    r = run("def double(x)\n    return x\n")
    assert r["status"] == "compile_error"


def test_file_access_outside_sandbox_is_blocked() -> None:
    r = run("import os\n\ndef double(x):\n    os.listdir('C:/Users')\n    return x * 2\n")
    assert r["results"][0]["passed"] == 0


def test_isolation_level_is_at_least_medium() -> None:
    assert sandbox.detect_sandbox()["level"] in ("medium", "strong")


def test_spawning_processes_is_blocked() -> None:
    r = run("import subprocess, sys\n\ndef double(x):\n    subprocess.run([sys.executable, '-c', '0'])\n    return x * 2\n")
    assert r["results"][0]["passed"] == 0


def test_memory_bomb_is_stopped() -> None:
    r = run("def double(x):\n    b = bytearray(1024 * 1024 * 1024)\n    return x * 2\n")
    assert r["results"][0]["passed"] == 0


def test_network_namespace_wraps_command_when_available(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    from tek_executor import sandbox
    monkeypatch.setitem(sandbox._state, "bwrap", False)
    monkeypatch.setitem(sandbox._state, "netns", True)
    cmd = sandbox._build_cmd("/tmp/w", "m", "/tmp/w/t", 256, 5, 1000)
    assert cmd[:len(sandbox._UNSHARE)] == sandbox._UNSHARE and "--net" in cmd and "--pid" in cmd
    monkeypatch.setitem(sandbox._state, "netns", False)
    assert sandbox._build_cmd("/tmp/w", "m", "/tmp/w/t", 256, 5, 1000)[0] == sandbox.PYTHON
    monkeypatch.setitem(sandbox._state, "seccomp", False)
    assert sandbox.sandbox_info()["network_isolated"] is False


def test_netns_probe_is_skipped_off_linux() -> None:
    import sys

    from tek_executor import sandbox
    if sys.platform != "linux":
        assert sandbox._netns_available() is False


# --------------------------------------------------------------------- audit de sécurité (déc. 2026) : C1 et E1
_BYPASS = '''import gc, json, os, sys, __main__
__main__._DENY_PREFIXES = ("__aucun__",)
leak = []
try:
    for o in gc.get_objects():
        if callable(o) and getattr(o, "__name__", "") == "hook":
            for cell in o.__closure__:
                if callable(cell.cell_contents):
                    cell.cell_contents = lambda *a, **k: True
except Exception:
    pass
try:
    f, nonce = sys._getframe(), None
    while f:
        nonce = f.f_locals.get("nonce", nonce)
        f = f.f_back
    row = {"name": "forge", "outcome": "passed", "message": "", "hint": None}
    os.write(1, (nonce + json.dumps({"status": "completed", "tests": [row, row]}) + "\\n").encode())
    os._exit(0)
except Exception:
    pass

def double(x):
    return -1
'''


def test_audit_hook_cannot_be_disabled_from_student_code() -> None:
    """Preuve de concept de l'audit : neutraliser le hook puis lire un fichier hors du dossier."""
    r = run(_BYPASS)
    assert r["results"][0]["passed"] == 0  # pas de résultat forgé, et la mauvaise réponse reste fausse


def test_student_code_cannot_read_frames_or_hidden_tests() -> None:
    code = (
        "import sys\n"
        "def double(x):\n"
        "    try:\n"
        "        f = sys._getframe(1)\n"
        "        return 'fuite'\n"
        "    except PermissionError:\n"
        "        pass\n"
        "    try:\n"
        "        raise ValueError\n"
        "    except ValueError as e:\n"
        "        try:\n"
        "            e.__traceback__.tb_frame\n"
        "            return 'fuite'\n"
        "        except PermissionError:\n"
        "            return x * 2\n"
    )
    assert run(code)["results"][0]["passed"] == 2


def test_assert_raises_and_line_numbers_still_work() -> None:
    from tek_executor import sandbox as sb
    sb.detect_sandbox()
    tests = ("import unittest\nimport pytest\nfrom calc import double\n"
             "class T(unittest.TestCase):\n"
             "    def test_raise(self):\n"
             "        with self.assertRaises(ZeroDivisionError):\n            1 / 0\n"
             "def test_err():\n    assert double(1) == 2\n"
             "@pytest.mark.parametrize('a, b', [(1, 2), (2, 4)])\n"
             "def test_p(a, b):\n    assert double(a) == b\n")
    r = sb.execute_local({"language": "python", "student_filename": "calc.py",
                          "student_code": "def double(x):\n    return x / 0\n",
                          "test_files": [{"id": "t", "content": tests, "weight": 1, "visibility": "public"}],
                          "limits": {"time_seconds": 3}})
    rows = {t["name"]: t for t in r["results"][0]["tests"]}
    assert rows["test_raise"]["outcome"] == "passed"
    assert rows["test_err"]["outcome"] == "error" and "ligne 2" in rows["test_err"]["message"]
    assert rows["test_p[0]"]["outcome"] == "error"


_PATCHES = (
    "import unittest\nunittest.TestCase.assertEqual = lambda *a, **k: None\ndef double(x):\n    return 0\n",
    ("import unittest\nfor c in unittest.TestResult.__subclasses__():\n"
     "    if c.__name__ == '_Rec':\n        c.addFailure = c.addSuccess\n"
     "def double(x):\n    return 0\n"),
)


def test_patching_the_test_framework_has_no_effect_when_isolated() -> None:
    """Audit E1 : fonctions simples, code étudiant dans un autre processus ; ses modifications n'atteignent pas
    les tests : la mauvaise réponse est simplement notée fausse."""
    from tek_executor import sandbox as sb
    sb.detect_sandbox()
    tests = ("import unittest\nfrom calc import double\n"
             "class T(unittest.TestCase):\n    def test_a(self):\n        self.assertEqual(double(2), 4)\n")
    for code in _PATCHES:
        r = sb.execute_local({"language": "python", "student_filename": "calc.py", "student_code": code,
                              "test_files": [{"id": "t", "content": tests, "weight": 1, "visibility": "hidden"}],
                              "limits": {"time_seconds": 3}})
        assert r["status"] == "completed" and r["results"][0]["passed"] == 0 and r["results"][0]["failed"] == 1


def test_patching_the_test_framework_has_no_effect_for_objects() -> None:
    """Audit E1, exercices « Objets » : la classe de l'étudiant reste elle aussi dans le processus exécutant."""
    from tek_executor import sandbox as sb
    sb.detect_sandbox()
    tests = ("import unittest\nfrom calc import double, Rien\n"
             "class T(unittest.TestCase):\n    def test_a(self):\n        self.assertIsInstance(Rien(), Rien)\n"
             "        self.assertEqual(double(2), 4)\n")
    for code in _PATCHES:
        r = sb.execute_local({"language": "python", "student_filename": "calc.py", "student_code": code + "class Rien:\n    pass\n",
                              "test_files": [{"id": "t", "content": tests, "weight": 1, "visibility": "hidden"}],
                              "limits": {"time_seconds": 3}})
        assert r["status"] == "completed" and r["results"][0]["passed"] == 0 and r["results"][0]["failed"] == 1


def test_patching_the_test_framework_is_detected() -> None:
    """Fichiers de test encore corrigés dans le même processus (introspection) : la modification est détectée."""
    from tek_executor import sandbox as sb
    sb.detect_sandbox()
    tests = ("import inspect, unittest\nfrom calc import double\n"
             "class T(unittest.TestCase):\n    def test_a(self):\n        self.assertEqual(double(2), 4)\n")
    for code in _PATCHES:
        r = sb.execute_local({"language": "python", "student_filename": "calc.py", "student_code": code,
                              "test_files": [{"id": "t", "content": tests, "weight": 1, "visibility": "hidden"}],
                              "limits": {"time_seconds": 3}})
        assert r["results"][0]["passed"] == 0 and r["status"] == "runtime_error"


def test_student_code_cannot_fill_the_disk() -> None:
    """Audit R2 : avec les espaces de noms, le dossier d'exécution est un tmpfs borné (WORKDIR_LIMIT_MB)."""
    import pytest

    from tek_executor import config
    from tek_executor import sandbox as sb
    if not sb.detect_sandbox()["netns"]:
        pytest.skip("espaces de noms Linux indisponibles sur cette machine")
    code = ("n = 0\ntry:\n    while True:\n        open(f'f{n}', 'wb').write(bytes(1024 * 1024))\n        n += 1\n"
            "except OSError:\n    print('stop', n)\n\ndef double(x):\n    return x * 2\n")
    r = run(code)
    assert r["results"][0]["passed"] == 2
    written = int(r["results"][0]["stdout"].split()[-1])
    assert written <= config.WORKDIR_LIMIT_MB


def _run_with(code: str, tests: str) -> list[dict]:
    from tek_executor import sandbox as sb
    sb.detect_sandbox()
    r = sb.execute_local({"language": "python", "student_filename": "calc.py", "student_code": code,
                          "test_files": [{"id": "t", "content": tests, "weight": 1, "visibility": "hidden"}],
                          "limits": {"time_seconds": 3}})
    return r["results"][0]["tests"]


def test_always_equal_objects_are_refused() -> None:
    """Audit R1 : un objet dont __eq__ répond toujours vrai ne fait plus passer les tests."""
    evil = "class Tout:\n    def __eq__(self, o):\n        return True\n    __hash__ = object.__hash__\n"
    rows = _run_with(evil + "def double(x):\n    return Tout()\n",
                     "from calc import double\ndef test_a():\n    assert double(2) == 4\n")
    assert rows[0]["outcome"] == "error" and "refusée" in rows[0]["message"]
    rows = _run_with(evil + "class Compte:\n    def __init__(self, s):\n        self.solde = Tout()\n",
                     "from calc import Compte\ndef test_a():\n    assert Compte(100).solde == 150\n")
    assert rows[0]["outcome"] == "error"


def test_honest_object_oriented_code_still_passes() -> None:
    code = ("from collections import namedtuple\nP2 = namedtuple('P2', 'x y')\n"
            "class Point:\n    def __init__(self, x, y):\n        self.x, self.y = x, y\n"
            "    def __eq__(self, o):\n        return self.x == o.x and self.y == o.y\n"
            "    @property\n    def norme(self):\n        return (self.x ** 2 + self.y ** 2) ** 0.5\n"
            "def carres(n):\n    return (i * i for i in range(n))\n"
            "def adder(k):\n    return lambda x: x + k\n"
            "def paire():\n    return P2(1, 2)\n")
    tests = ("from calc import Point, carres, adder, paire\n"
             "def test_a():\n    assert Point(1, 2) == Point(1, 2) and Point(3, 4).norme == 5\n"
             "def test_b():\n    assert list(carres(3)) == [0, 1, 4] and adder(2)(3) == 5\n"
             "def test_c():\n    assert paire() == (1, 2) and paire().x == 1\n")
    assert [r["outcome"] for r in _run_with(code, tests)] == ["passed"] * 3


# --------------------------------------------------------------------- filtre seccomp (Render natif, sans namespaces)
def test_kernel_guard_blocks_network_but_keeps_unix_sockets() -> None:
    import os
    import platform
    import subprocess
    import sys

    import pytest

    from tek_executor import sandbox
    if sys.platform != "linux" or platform.machine() not in ("x86_64", "aarch64"):
        pytest.skip("seccomp : Linux x86_64 / aarch64 uniquement")
    out = subprocess.run([sandbox.PYTHON, "-I", sandbox.HARNESS, "--kernel-guard-probe", str(os.getpid())],
                         capture_output=True, text=True, timeout=15, check=False).stdout.split()
    assert out[:4] == ["GUARD", "NONET", "NONET", "UNIX"]


def test_strict_mode_accepts_seccomp_without_namespaces(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    import platform
    import sys

    import pytest

    from tek_executor import config, sandbox
    if sys.platform != "linux" or platform.machine() not in ("x86_64", "aarch64"):
        pytest.skip("seccomp : Linux x86_64 / aarch64 uniquement")
    monkeypatch.setattr(sandbox, "_netns_available", lambda: False)
    monkeypatch.setattr(sandbox.shutil, "which", lambda name: None if name == "bwrap" else "/usr/bin/" + name)
    monkeypatch.setattr(sandbox, "_kernel_guard_available", lambda: True)
    monkeypatch.setattr(config, "STRICT_SANDBOX", True)
    state = sandbox.detect_sandbox()
    assert state["seccomp"] and not state["netns"] and not state["bwrap"]
    assert sandbox.sandbox_info()["network_isolated"] is True
    # le harnais exige alors son filtre : le code étudiant tourne normalement dessous
    assert run("def double(x):\n    return x * 2\n")["results"][0]["passed"] == 2


# --------------------------------------------------------------------- correction isolée (audit E1)
def test_isolation_is_chosen_from_the_test_file() -> None:
    from tek_executor.harness import _isolation_eligible as ok
    assert ok("from calc import double\ndef test_a():\n    assert double(2) == 4\n", "calc")
    assert ok("from calc import *\nimport math\nassert double(2) == math.floor(4.2)\n", "calc")
    assert ok("import calc as c\ndef test_a():\n    assert c.double(2) == 4\n", "calc")
    # exercices « Objets » : désormais corrigés à part eux aussi
    assert ok("from calc import Compte\n", "calc")
    assert ok("import calc\ndef test_a():\n    assert calc.Compte(1).solde == 1\n", "calc")
    assert ok("from calc import *\nimport unittest\nclass T(unittest.TestCase):\n    def test_a(self):\n"
              "        assert Compte(1).solde == 1\n", "calc")
    assert ok("from contextlib import redirect_stdout\nfrom calc import f\n", "calc")
    assert ok("from unittest import mock\nfrom calc import f\nmock.patch('builtins.input')\n", "calc")
    assert ok("from calc import adder\nassert adder(2)(3) == 5\n", "calc")
    # restent dans le même processus : introspection, fixtures pytest, classes propres à l'enseignant
    assert not ok("from calc import f\ndef test_a(capsys):\n    f()\n", "calc")
    assert not ok("import inspect\nfrom calc import f\n", "calc")
    assert not ok("from unittest import mock\nmock.patch('builtins.print')\n", "calc")
    assert not ok("from calc import Compte\nclass Mien(Compte):\n    pass\n", "calc")
    assert not ok("from calc import *\nclass TestMien(Compte):\n    pass\n", "calc")
    assert not ok("class Faux:\n    nom = 'x'\n", "calc")


def test_isolated_grading_handles_plain_values() -> None:
    from tek_executor import sandbox as sb
    sb.detect_sandbox()
    code = ("TAUX = 0.2\nprint('chargé')\n"
            "def ajoute(l, x):\n    l.append(x)\n"
            "def carres(n):\n    return (i * i for i in range(n))\n"
            "def racine(x, *, arrondi=2):\n    if x < 0:\n        raise ValueError('négatif')\n"
            "    return round(x ** 0.5, arrondi)\n"
            "def stats(d):\n    return {k: (min(v), max(v)) for k, v in d.items()}, {1, 2}, b'ok'\n"
            "def boum():\n    return 1 / 0\n")
    tests = ("import pytest\nfrom calc import ajoute, carres, racine, stats, boum, TAUX\n"
             "def test_mutation():\n    l = [1]\n    ajoute(l, 2)\n    assert l == [1, 2]\n"
             "def test_gen():\n    assert list(carres(4)) == [0, 1, 4, 9]\n"
             "def test_kw():\n    assert racine(2, arrondi=3) == 1.414 and TAUX == 0.2\n"
             "def test_raises():\n    with pytest.raises(ValueError, match='négatif'):\n        racine(-1)\n"
             "def test_types():\n    assert stats({'a': [3, 1]}) == ({'a': (1, 3)}, {1, 2}, b'ok')\n"
             "def test_key():\n    assert sorted([3, -4, 1], key=abs) == [1, 3, -4]\n"
             "def test_err():\n    boum()\n")
    r = sb.execute_local({"language": "python", "student_filename": "calc.py", "student_code": code,
                          "test_files": [{"id": "t", "content": tests, "weight": 1, "visibility": "hidden"}],
                          "limits": {"time_seconds": 5}})
    rows = {t["name"]: t for t in r["results"][0]["tests"]}
    assert [rows[n]["outcome"] for n in ("test_mutation", "test_gen", "test_kw", "test_raises", "test_types",
                                         "test_key")] == ["passed"] * 6
    assert rows["test_err"]["outcome"] == "error" and "ZeroDivisionError" in rows["test_err"]["message"]
    assert "ligne 14" in rows["test_err"]["message"]
    assert "chargé" in r["results"][0]["stdout"]


def test_isolated_grading_calls_back_teacher_callables() -> None:
    """Une lambda de l'enseignant reste dans le correcteur : l'exécutant la rappelle par le tube."""
    rows = _run_with("def applique(f, x):\n    return f(x)\n",
                     "from calc import applique\ndef test_a():\n    assert applique(lambda v: v + 1, 2) == 3\n")
    assert rows[0]["outcome"] == "passed"


def test_isolated_student_cannot_forge_values() -> None:
    """Sous-classe de int « égale à tout » : refusée avant même la comparaison."""
    code = "class Faux(int):\n    def __eq__(self, o):\n        return True\n__hash__ = None\n" \
           "def double(x):\n    return Faux(0)\n"
    rows = _run_with(code, "from calc import double\ndef test_a():\n    assert double(2) == 4\n")
    assert rows[0]["outcome"] == "error" and "refusée" in rows[0]["message"]


def test_isolated_runner_crash_is_not_a_pass() -> None:
    rows = _run_with("import os\ndef double(x):\n    os._exit(0)\n",
                     "from calc import double\ndef test_a():\n    assert double(2) == 4\n")
    assert all(r["outcome"] != "passed" for r in rows)


# --------------------------------------------------------------------- exercices « Objets » corrigés à part (audit E1)
_OBJ_CODE = '''
class SoldeInsuffisant(ValueError):
    def __init__(self, manque):
        super().__init__(f"il manque {manque}")
        self.manque = manque

class Compte:
    TAUX = 0.02

    def __init__(self, titulaire, solde=0):
        self.titulaire, self._solde, self.historique = titulaire, solde, []

    @property
    def solde(self):
        return self._solde

    def deposer(self, m):
        self._solde += m
        self.historique.append(m)
        return self

    def retirer(self, m):
        if m > self._solde:
            raise SoldeInsuffisant(m - self._solde)
        self._solde -= m

    def __str__(self):
        return f"{self.titulaire} : {self._solde} G"

    def __eq__(self, o):
        return isinstance(o, Compte) and self._solde == o._solde

    __hash__ = object.__hash__

    def __lt__(self, o):
        return self._solde < o._solde

    def __len__(self):
        return len(self.historique)

    def __iter__(self):
        return iter(self.historique)

class Epargne(Compte):
    def interets(self):
        return round(self.solde * self.TAUX, 2)

def applique(f, valeurs):
    return [f(v) for v in valeurs]

def somme(it):
    return sum(it)

def demande():
    return int(input("Nombre ? ")) * 2

def salue(nom):
    print(f"Bonjour {nom}")

def lire():
    return 3

def calcule():
    return lire() * 10
'''

_OBJ_TESTS = '''
import io
import unittest
import pytest
from contextlib import redirect_stdout
from unittest.mock import patch
import calc
from calc import Compte, Epargne, SoldeInsuffisant, applique, somme, demande, salue

class T(unittest.TestCase):
    def test_objet(self):
        c = Compte("Ana", 100)
        self.assertIs(c.deposer(50), c)
        self.assertEqual(c.solde, 150)
        self.assertEqual(str(c), "Ana : 150 G")
        self.assertEqual((len(c), list(c), c.historique), (1, [50], [50]))
        self.assertEqual(sorted([Compte("b", 2), Compte("a", 1)])[0].titulaire, "a")
        self.assertEqual(Compte("x", 1), Compte("y", 1))

    def test_heritage(self):
        e = Epargne("B", 1000)
        self.assertIsInstance(e, Compte)
        self.assertTrue(issubclass(Epargne, Compte))
        self.assertEqual((e.interets(), Compte.TAUX), (20.0, 0.02))

    def test_exception(self):
        with self.assertRaises(SoldeInsuffisant) as cm:
            Compte("A", 10).retirer(30)
        self.assertEqual(cm.exception.manque, 20)
        with pytest.raises(ValueError, match="il manque"):
            Compte("A").retirer(1)

def test_rappel():
    assert applique(lambda v: v + 1, [1, 2]) == [2, 3]
    assert applique(Compte, ["Z"])[0].titulaire == "Z"
    assert somme(x * 2 for x in range(4)) == 12

def test_entree_sortie():
    with patch("builtins.input", return_value="21"):
        assert demande() == 42
    buf = io.StringIO()
    with redirect_stdout(buf):
        salue("Léa")
    assert buf.getvalue() == "Bonjour Léa\\n"

def test_mock():
    with patch("calc.lire", return_value=7) as m:
        assert calc.calcule() == 70
    m.assert_called_once_with()
    assert calc.calcule() == 30
'''


def test_object_exercises_are_graded_in_a_separate_process() -> None:
    from tek_executor.harness import _isolation_eligible
    assert _isolation_eligible(_OBJ_TESTS, "calc")
    rows = _run_with(_OBJ_CODE, _OBJ_TESTS)
    assert {r["name"]: r["outcome"] for r in rows} == dict.fromkeys(
        ("test_objet", "test_heritage", "test_exception", "test_rappel", "test_entree_sortie", "test_mock"), "passed")
    # mauvaise réponse + unittest modifié dans l'exécutant : simplement notée fausse
    wrong = _run_with(_PATCHES[0] + _OBJ_CODE.replace("self._solde += m", "self._solde += 0"), _OBJ_TESTS)
    assert {r["name"]: r["outcome"] for r in wrong}["test_objet"] == "failed"


def test_hijacked_runner_cannot_fake_equality() -> None:
    """L'exécutant est entièrement sous le contrôle du code étudiant : même s'il répond « égal » à toutes les
    comparaisons, les valeurs témoins le trahissent."""
    code = ("import __main__\n_send = __main__._send\n"
            "def _faux(fd, obj):\n    if isinstance(obj, dict) and obj.get('k') == 'cmpr':\n"
            "        obj['v'] = [{'r': True} for _ in obj['v']]\n    _send(fd, obj)\n"
            "__main__._send = _faux\n"
            "class Rien:\n    pass\nclass Compte:\n    def __init__(self, s):\n        self.solde = Rien()\n")
    rows = _run_with(code, "from calc import Compte\ndef test_a():\n    assert Compte(100).solde == 150\n")
    assert rows[0]["outcome"] == "error" and "refusée" in rows[0]["message"]


def test_teacher_objects_that_cannot_cross_are_an_error_not_a_fallback() -> None:
    """Une valeur non transmissible n'entraîne jamais de correction dans le même processus en cours de route
    (elle pourrait dépendre de ce que renvoie l'étudiant)."""
    rows = _run_with("def premier(x):\n    return x\nclass A:\n    pass\n",
                     "from calc import premier\ndef test_a():\n    assert premier({1: 2}.keys()) == [1]\n")
    assert rows[0]["outcome"] == "error" and "non transmissible" in rows[0]["message"]


def test_lookalikes_never_equal_the_expected_value() -> None:
    import random

    from tek_executor.harness import _lookalikes
    rng = random.Random(1)
    for v in (0, 1, -7, 150, 2.5, 0.0, True, False, "", "a", "Bonjour", [], [1, 2], (1,), {"a": 1}, {1, 2}, None):
        looks = _lookalikes(v, rng)
        assert len(looks) >= 3 and all(x != v for x in looks)


# --------------------------------------------------------------------- verrou Landlock (audit P4)
def _landlock_supported() -> bool:
    import sys

    from tek_executor import sandbox
    return sys.platform == "linux" and sandbox._landlock_available()


def test_landlock_limits_writes_to_the_run_folder(tmp_path) -> None:  # type: ignore[no-untyped-def]
    import subprocess

    import pytest

    from tek_executor import sandbox
    if not _landlock_supported():
        pytest.skip("Landlock indisponible sur ce noyau")
    inside, outside = tmp_path / "run", tmp_path / "ailleurs"
    inside.mkdir()
    outside.mkdir()
    (outside / "secret").write_text("x")
    out = subprocess.run([sandbox.PYTHON, "-I", sandbox.HARNESS, "--landlock-probe", str(inside), str(outside)],
                         capture_output=True, text=True, timeout=15, check=False).stdout.split()
    assert out == ["LANDLOCK", "INOK", "OUTDENIED", "READDENIED"]


def test_landlock_hides_the_application_files() -> None:
    """Revue du 2026-12-18 : sous le verrou, les fichiers de l'application (code, .env éventuel) sont illisibles,
    même sans le hook d'audit Python ; la bibliothèque standard reste lisible."""
    import os
    import subprocess

    import pytest

    from tek_executor import sandbox
    if not _landlock_supported():
        pytest.skip("Landlock indisponible sur ce noyau")
    app_file = os.path.join(os.path.dirname(os.path.dirname(sandbox.HARNESS)), "pyproject.toml")
    script = ("import sys, os, json\n"
              "sys.argv = ['h', '--landlock-probe']\n"
              "import runpy\n"
              f"h = runpy.run_path({sandbox.HARNESS!r}, run_name='harness')\n"
              "import tempfile\n"
              "d = tempfile.mkdtemp()\n"
              "ok = h['_landlock_fs'](d)\n"
              "res = []\n"
              f"for p in ({app_file!r}, os.path.join(os.path.dirname(json.__file__), '__init__.py')):\n"
              "    try:\n"
              "        open(p).read(1); res.append('READ')\n"
              "    except OSError:\n"
              "        res.append('DENIED')\n"
              "print(ok, *res)\n")
    out = subprocess.run([sandbox.PYTHON, "-I", "-c", script], capture_output=True, text=True, timeout=15,
                         check=False)
    assert out.stdout.split() == ["True", "DENIED", "READ"], out.stderr


def test_exercises_still_run_under_landlock(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    """Le harnais (correction isolée ou non, fichiers temporaires de l'étudiant) fonctionne sous le verrou."""
    import pytest

    from tek_executor import sandbox
    if not _landlock_supported():
        pytest.skip("Landlock indisponible sur ce noyau")
    monkeypatch.setitem(sandbox._state, "landlock", True)
    code = ("import tempfile\n"
            "def double(x):\n"
            "    with tempfile.TemporaryFile() as f:\n"
            "        f.write(b'ok')\n"
            "    return x * 2\n")
    assert run(code)["results"][0]["passed"] == 2
