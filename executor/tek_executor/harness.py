"""Harnais d'exécution — tourne DANS le bac à sable, lancé par sandbox.py.

Usage : python -I harness.py <workdir> <module_étudiant> <fichier_test> <mem_mo> <cpu_s> <sortie_max>

Le fichier de test est lu puis EFFACÉ avant que le code de l'étudiant ne s'exécute (BR-040).
Sa première ligne est un nonce qui authentifie la ligne de résultat écrite sur la sortie réelle.
Aucun traceback du fichier de test n'est jamais renvoyé : seulement des messages courts.
"""
import ast
import importlib
import io
import json
import os
import sys
import traceback
import unittest

if sys.platform != "win32":  # rlimits : POSIX uniquement (sous Windows, les limites viennent du Job Object)
    import resource

MAX_MSG = 300
_MEM_HIT = {"flag": False}  # un MemoryError dans un test => statut global memory_limit


# ------------------------------------------------------------------ limites & isolation applicative
def _set_limits(mem_mb: int, cpu_s: int) -> None:
    if sys.platform != "win32":  # sous Windows, les limites sont imposées par le Job Object (sandbox.py)
        mem = mem_mb * 1024 * 1024
        for res, val in (
            (resource.RLIMIT_AS, (mem, mem)),
            (resource.RLIMIT_CPU, (cpu_s, cpu_s + 1)),
            (resource.RLIMIT_FSIZE, (2_000_000, 2_000_000)),
            (resource.RLIMIT_NOFILE, (64, 64)),
            (resource.RLIMIT_NPROC, (64, 64)),
            (resource.RLIMIT_CORE, (0, 0)),
        ):
            try:
                resource.setrlimit(res, val)
            except (ValueError, OSError):
                pass  # limite non abaissable dans cet environnement : les autres restent appliquées


def _block_dangerous() -> None:
    """Défense en profondeur (le vrai cloisonnement est fait par l'OS : uid dédié, rlimits, bwrap)."""

    def deny(*_a, **_k):
        raise PermissionError("Cette opération est interdite dans l'environnement d'exécution.")

    import socket
    import subprocess

    for name in ("socket", "create_connection", "getaddrinfo", "gethostbyname", "gethostbyname_ex", "socketpair"):
        if hasattr(socket, name):
            setattr(socket, name, deny)
    for name in ("Popen", "run", "call", "check_call", "check_output", "getoutput", "getstatusoutput"):
        setattr(subprocess, name, deny)
    for name in (
        "system", "popen", "fork", "forkpty", "execl", "execle", "execlp", "execlpe", "execv", "execve",
        "execvp", "execvpe", "spawnl", "spawnle", "spawnlp", "spawnlpe", "spawnv", "spawnve", "spawnvp",
        "spawnvpe", "posix_spawn", "posix_spawnp",
    ):
        if hasattr(os, name):
            setattr(os, name, deny)


# Événements d'audit toujours refusés (réseau, processus, accès bas niveau, registre Windows…)
_DENY_PREFIXES = (
    "socket.", "subprocess.", "os.system", "os.exec", "os.spawn", "os.posix_spawn", "os.fork", "os.forkpty",
    "os.startfile", "os.kill", "os.killpg", "os.putenv", "os.unsetenv", "pty.", "ctypes.", "_winapi.", "winreg.",
    "msvcrt.", "_posixsubprocess.", "webbrowser.", "urllib.Request", "http.client.", "ftplib.", "smtplib.",
    "imaplib.", "poplib.", "nntplib.", "telnetlib.", "sys.addaudithook", "sys.remote_exec", "mmap.",
)
# Événements portant un chemin : autorisés seulement dans les dossiers permis
_PATH_READ_EVENTS = {"os.listdir", "os.scandir", "glob.glob", "glob.glob/2", "os.chdir"}
_PATH_WRITE_EVENTS = {"os.remove", "os.rmdir", "os.rename", "os.replace", "os.mkdir", "os.chmod", "os.chown",
                      "os.link", "os.symlink", "os.truncate", "os.utime", "shutil.rmtree", "shutil.move",
                      "shutil.copyfile", "shutil.copytree", "shutil.chown", "shutil.make_archive", "shutil.unpack_archive"}
_WRITE_FLAGS = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_APPEND | os.O_TRUNC


def _install_audit_hook(workdir: str) -> None:
    """Garde-fou irrévocable : le code de l'étudiant ne lit que son dossier et la bibliothèque Python,
    n'écrit que dans son dossier, et n'a ni réseau, ni processus, ni ctypes. (Ajouté avant le code étudiant.)"""
    def norm(p):  # opérations purement textuelles : aucun événement d'audit déclenché
        return os.path.normcase(os.path.abspath(p))

    work = norm(workdir)
    read_roots = tuple({norm(p) for p in (workdir, sys.prefix, sys.base_prefix, sys.exec_prefix) if p})
    devnull = norm(os.devnull)

    def inside(path, roots) -> bool:
        if isinstance(path, int) or path is None:
            return True  # descripteur déjà ouvert
        try:
            p = norm(os.fsdecode(path))
        except (TypeError, ValueError):
            return False
        return p == devnull or any(p == r or p.startswith(r + os.sep) for r in roots)

    def hook(event, args):
        if event.startswith(_DENY_PREFIXES):
            raise PermissionError("Cette opération est interdite dans l'environnement d'exécution.")
        if event == "open":
            path, mode, flags = (tuple(args) + (None, None, None))[:3]
            writing = (isinstance(mode, str) and any(c in mode for c in "wax+")) or (
                isinstance(flags, int) and flags & _WRITE_FLAGS)
            if not inside(path, (work,) if writing else read_roots):
                raise PermissionError("Accès refusé : seuls les fichiers de ton dossier d'exercice sont accessibles.")
        elif event in _PATH_READ_EVENTS:
            if args and not inside(args[0], read_roots):
                raise PermissionError("Accès refusé : seuls les fichiers de ton dossier d'exercice sont accessibles.")
        elif event in _PATH_WRITE_EVENTS:
            if any(isinstance(a, (str, bytes, os.PathLike)) and not inside(a, (work,)) for a in args):
                raise PermissionError("Accès refusé : seuls les fichiers de ton dossier d'exercice sont modifiables.")

    sys.addaudithook(hook)


class _Capped(io.TextIOBase):
    """Capture la sortie de l'étudiant avec une taille maximale (sortie tronquée)."""

    def __init__(self, limit: int):
        self.parts: list[str] = []
        self.size = 0
        self.limit = limit
        self.truncated = False

    def writable(self):
        return True

    def write(self, s):
        n = len(s)
        room = self.limit - self.size
        if room > 0:
            take = s[:room]
            self.parts.append(take)
            self.size += len(take)
            if len(take) < n:
                self.truncated = True
        else:
            self.truncated = True
        return n

    def getvalue(self):
        return "".join(self.parts)


# ------------------------------------------------------------------ description des erreurs
def _student_line(tb, student_path: str):
    line = None
    for fr in traceback.extract_tb(tb):
        if fr.filename == student_path:
            line = fr.lineno
    return line


def _short(text: str) -> str:
    lines = [line for line in str(text).strip().splitlines() if line.strip()][:3]
    out = " ".join(lines)
    return out[:MAX_MSG]


def _hint(kind: str, etype: str, msg: str) -> dict:
    if kind == "failure":
        if msg.startswith("None !=") or msg.startswith("None is not") or msg.startswith("None =="):
            return {"code": "returned_none"}
        return {"code": "assertion"}
    if "NoneType" in msg:
        return {"code": "returned_none"}
    if etype in ("ImportError", "ModuleNotFoundError") or (etype == "AttributeError" and "has no attribute" in msg):
        return {"code": "missing_name"}
    if etype == "TypeError" and ("positional argument" in msg or "required" in msg or "takes" in msg):
        return {"code": "arity"}
    return {"code": "exception", "type": etype}


def _describe_error(exc: BaseException, student_path: str):
    if isinstance(exc, MemoryError):
        _MEM_HIT["flag"] = True
    etype = type(exc).__name__
    msg = _short(f"{etype}: {exc}")
    line = _student_line(exc.__traceback__, student_path)
    if line:
        msg += f" (ligne {line} de ton fichier)"
    return msg, _hint("error", etype, str(exc))


def _row(name, outcome, message="", hint=None):
    return {"name": name, "outcome": outcome, "message": message, "hint": hint}


# ------------------------------------------------------------------ extraction des noms de tests (AST)
def _expected_names(tree: ast.Module) -> list[str]:
    names = []
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name.startswith("test"):
            names.append(node.name)
        elif isinstance(node, ast.ClassDef):
            names += [f"{node.name}.{n.name}" for n in node.body if isinstance(n, ast.FunctionDef) and n.name.startswith("test")]
    return names


# ------------------------------------------------------------------ exécution des tests
class _Rec(unittest.TestResult):
    def __init__(self, student_path):
        super().__init__()
        self.rows = []
        self.student_path = student_path

    @staticmethod
    def _name(test):
        return getattr(test, "_testMethodName", str(test))

    def addSuccess(self, test):
        self.rows.append(_row(self._name(test), "passed"))

    def addFailure(self, test, err):
        msg = _short(err[1])
        self.rows.append(_row(self._name(test), "failed", msg, _hint("failure", "AssertionError", str(err[1]))))

    def addError(self, test, err):
        msg, hint = _describe_error(err[1], self.student_path)
        self.rows.append(_row(self._name(test), "error", msg, hint))

    def addSubTest(self, test, subtest, err):
        if err is not None:
            if issubclass(err[0], AssertionError):
                self.addFailure(test, err)
            else:
                self.addError(test, err)

    def addSkip(self, test, reason):
        pass


def _call_pytest_style(name, fn, args, student_path):
    try:
        fn(*args)
        return _row(name, "passed")
    except AssertionError as e:
        return _row(name, "failed", _short(str(e)), _hint("failure", "AssertionError", str(e)))
    except BaseException as e:  # SystemExit, KeyboardInterrupt du code étudiant inclus
        if type(e).__name__ == "Skipped":
            return None
        if type(e).__name__ == "Failed":
            return _row(name, "failed", _short(str(e)))
        if isinstance(e, MemoryError):
            raise
        msg, hint = _describe_error(e, student_path)
        return _row(name, "error", msg, hint)


def _param_sets(fn):
    """Support minimal de @pytest.mark.parametrize."""
    for mark in getattr(fn, "pytestmark", []) or []:
        if getattr(mark, "name", "") == "parametrize" and len(mark.args) >= 2:
            names, values = mark.args[0], mark.args[1]
            if isinstance(names, str):
                names = [n.strip() for n in names.split(",")]
            for i, v in enumerate(values):
                v = getattr(v, "values", v)  # pytest.param(...)
                v = v if len(names) > 1 else (v,)
                yield i, tuple(v)
            return
    yield None, ()


def _run_functions(ns, rows, student_path):
    import inspect

    items = [(n, o) for n, o in ns.items() if n.startswith("test") and inspect.isfunction(o)]
    for cls_name, cls in [(n, o) for n, o in ns.items() if n.startswith("Test") and inspect.isclass(o) and not issubclass(o, unittest.TestCase)]:
        try:
            inst = cls()
        except BaseException:
            continue
        for m_name in dir(inst):
            if m_name.startswith("test") and callable(getattr(inst, m_name)):
                items.append((f"{cls_name}.{m_name}", getattr(inst, m_name)))
    for name, fn in items:
        for idx, args in _param_sets(fn):
            label = name if idx is None else f"{name}[{idx}]"
            needed = len(inspect.signature(fn).parameters) - len(args) if idx is not None else len(inspect.signature(fn).parameters)
            if needed > 0:
                rows.append(_row(label, "error", "Fixtures pytest non prises en charge par la plateforme."))
                continue
            r = _call_pytest_style(label, fn, args, student_path)
            if r:
                rows.append(r)


def _run_simple_asserts(tree, ns, rows, student_path):
    k = 0
    remaining = [s for s in tree.body if isinstance(s, ast.Assert)]
    for stmt in tree.body:
        code = compile(ast.fix_missing_locations(ast.Module(body=[stmt], type_ignores=[])), "<tests>", "exec")
        if isinstance(stmt, ast.Assert):
            k += 1
            remaining.pop(0)
            try:
                exec(code, ns)
                rows.append(_row(f"assertion {k}", "passed"))
            except AssertionError as e:
                rows.append(_row(f"assertion {k}", "failed", _short(str(e)), _hint("failure", "AssertionError", str(e))))
            except MemoryError:
                raise
            except BaseException as e:
                msg, hint = _describe_error(e, student_path)
                rows.append(_row(f"assertion {k}", "error", msg, hint))
        else:
            try:
                exec(code, ns)
            except MemoryError:
                raise
            except BaseException as e:
                msg, hint = _describe_error(e, student_path)
                if remaining:
                    for j in range(len(remaining)):
                        rows.append(_row(f"assertion {k + j + 1}", "error", msg, hint))
                else:
                    rows.append(_row("(préparation)", "error", msg, hint))
                return


def _run_tests(src: str, student_path: str) -> dict:
    try:
        tree = ast.parse(src)
    except SyntaxError:
        return {"status": "runtime_error", "message": "Le fichier de test est invalide.", "tests": []}
    ns: dict[str, object] = {"__name__": "teacher_tests", "__file__": "<tests>"}
    rows: list[dict] = []
    expected = _expected_names(tree)
    has_class_tests = any(
        isinstance(n, ast.ClassDef) and any(
            (isinstance(b, ast.Name) and b.id == "TestCase") or (isinstance(b, ast.Attribute) and b.attr == "TestCase")
            for b in n.bases
        )
        for n in tree.body
    )
    top_asserts = any(isinstance(n, ast.Assert) for n in tree.body)
    if top_asserts and not expected and not has_class_tests:
        _run_simple_asserts(tree, ns, rows, student_path)
        return {"status": "completed", "tests": rows}
    try:
        exec(compile(tree, "<tests>", "exec"), ns)
    except MemoryError:
        raise
    except BaseException as e:  # typiquement ImportError : nom absent du fichier étudiant
        msg, hint = _describe_error(e, student_path)
        names = expected or ["(préparation)"]
        return {"status": "completed", "tests": [_row(n, "error", msg, hint) for n in names]}

    rec = _Rec(student_path)
    for cls in [o for o in ns.values() if isinstance(o, type) and issubclass(o, unittest.TestCase) and o is not unittest.TestCase]:
        unittest.defaultTestLoader.loadTestsFromTestCase(cls).run(rec)
    rows.extend(rec.rows)
    _run_functions(ns, rows, student_path)
    return {"status": "completed", "tests": rows}


def _run(src: str, modname: str, workdir: str) -> dict:
    student_path = os.path.join(workdir, modname + ".py")
    with open(student_path, encoding="utf-8") as f:
        code = f.read()
    try:
        compile(code, student_path, "exec")
    except SyntaxError as e:
        return {"status": "compile_error", "message": _short(f"SyntaxError: {e.msg} (ligne {e.lineno})"), "tests": []}
    try:
        importlib.import_module(modname)
    except MemoryError:
        raise
    except BaseException as e:  # exit(), exceptions au chargement, etc.
        msg, _ = _describe_error(e, student_path)
        return {"status": "runtime_error", "message": msg, "tests": []}
    result = _run_tests(src, student_path)
    if _MEM_HIT["flag"]:
        return {"status": "memory_limit", "message": "Mémoire dépassée.", "tests": []}
    return result


def main() -> None:
    workdir, modname, tpath, mem_mb, cpu_s, out_limit = sys.argv[1:7]
    with open(tpath, encoding="utf-8") as f:
        raw = f.read()
    os.remove(tpath)  # BR-040 : effacé AVANT l'exécution du code de l'étudiant
    nonce, _, src = raw.partition("\n")
    real_out = os.fdopen(os.dup(1), "w", encoding="utf-8")
    _set_limits(int(mem_mb), int(cpu_s))
    cap = _Capped(int(out_limit))
    sys.stdout = sys.stderr = cap
    sys.stdin = open(os.devnull)
    _block_dangerous()
    os.chdir(workdir)
    sys.path.insert(0, workdir)
    _install_audit_hook(workdir)
    try:
        result = _run(src, modname, workdir)
    except MemoryError:
        result = {"status": "memory_limit", "message": "Mémoire dépassée.", "tests": []}
    except BaseException as e:
        result = {"status": "runtime_error", "message": _short(f"{type(e).__name__}: {e}"), "tests": []}
    result["stdout"] = cap.getvalue()[:8000]
    result["stdout_truncated"] = cap.truncated or cap.size > 8000
    try:
        real_out.write(nonce + json.dumps(result) + "\n")
        real_out.flush()
    finally:
        os._exit(0)  # évite que des threads ou atexit de l'étudiant prolongent le processus


if __name__ == "__main__":
    main()
