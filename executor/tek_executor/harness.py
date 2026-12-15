"""Harnais d'exécution — tourne DANS le bac à sable, lancé par sandbox.py.

Usage : python -I harness.py <workdir> <module_étudiant> <fichier_test> <mem_mo> <cpu_s> <sortie_max>

Le fichier de test est lu puis EFFACÉ avant que le code de l'étudiant ne s'exécute (BR-040).
Sa première ligne est un nonce qui authentifie la ligne de résultat écrite sur la sortie réelle.
Aucun traceback du fichier de test n'est jamais renvoyé : seulement des messages courts.
"""
# Tous les modules du harnais sont importés ici, AVANT le hook d'audit : certains (namedtuple dans fractions,
# decimal…) lisent les cadres d'appel pendant leur import, ce que le hook interdit ensuite.
import ast
import collections
import datetime
import decimal
import fractions
import functools
import importlib
import io
import json
import os
import random
import sys
import traceback
import types
import unittest

if sys.platform != "win32":  # rlimits : POSIX uniquement (sous Windows, les limites viennent du Job Object)
    import resource

MAX_MSG = 300
_MEM_HIT = {"flag": False}  # un MemoryError dans un test => statut global memory_limit
_LINE: list = []  # student_line fournie par _install_audit_hook (seule à pouvoir lire les cadres d'une trace)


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


# Filtre seccomp (noyau Linux, sans privilège) : coupe le réseau même quand bwrap et les espaces de noms sont
# indisponibles (runtime natif Render). socket() n'accepte plus que AF_UNIX ; io_uring (qui sait ouvrir des
# sockets), ptrace et process_vm_readv/writev (lecture de la mémoire d'un autre processus) sont refusés.
# Le filtre est hérité par tout processus enfant et ne peut plus être retiré (PR_SET_NO_NEW_PRIVS).
_SECCOMP_ARCH = {  # machine : (AUDIT_ARCH, socket, io_uring_setup, ptrace, process_vm_readv, process_vm_writev)
    "x86_64": (0xC000003E, 41, 425, 101, 310, 311),
    "aarch64": (0xC00000B7, 198, 425, 117, 270, 271),
}


def _kernel_net_guard() -> bool:
    """Installe le filtre seccomp. Renvoie False si le noyau ou l'architecture ne le permettent pas."""
    if sys.platform != "linux":
        return False
    arch = _SECCOMP_ARCH.get(os.uname().machine)
    if arch is None:
        return False
    import ctypes

    audit_arch, nr_socket, *denied = arch
    ld_w, jeq, jge, ret = 0x20, 0x15, 0x35, 0x06
    allow, kill = 0x7FFF0000, 0x80000000
    eacces = 0x00050000 | 13
    # (code, saut si vrai, saut si faux, constante) ; les sauts comptent les instructions à passer.
    prog = [
        (ld_w, 0, 0, 4),  # 0 : seccomp_data.arch
        (jeq, 1, 0, audit_arch),  # 1
        (ret, 0, 0, kill),  # 2 : autre ABI (int 0x80 en 32 bits…) : processus tué
        (ld_w, 0, 0, 0),  # 3 : seccomp_data.nr
        (jge, 0, 1, 0x40000000),  # 4
        (ret, 0, 0, eacces),  # 5 : ABI x32
        (jeq, 0, 4, nr_socket),  # 6 : pas socket() -> 11
        (ld_w, 0, 0, 16),  # 7 : args[0] = famille d'adresses
        (jeq, 0, 1, 1),  # 8 : AF_UNIX ?
        (ret, 0, 0, allow),  # 9
        (ret, 0, 0, eacces),  # 10 : socket() réseau refusé
    ]
    for nr in denied:  # 11… : l'accumulateur contient encore le numéro d'appel système
        prog += [(jeq, 0, 1, nr), (ret, 0, 0, eacces)]
    prog.append((ret, 0, 0, allow))

    class SockFilter(ctypes.Structure):
        _fields_ = [("code", ctypes.c_ushort), ("jt", ctypes.c_ubyte), ("jf", ctypes.c_ubyte), ("k", ctypes.c_uint)]

    class SockFprog(ctypes.Structure):
        _fields_ = [("len", ctypes.c_ushort), ("filter", ctypes.POINTER(SockFilter))]

    arr = (SockFilter * len(prog))(*[SockFilter(*i) for i in prog])
    fprog = SockFprog(len(prog), arr)
    libc = ctypes.CDLL(None, use_errno=True)
    libc.prctl.argtypes = [ctypes.c_int, ctypes.c_ulong, ctypes.c_void_p, ctypes.c_ulong, ctypes.c_ulong]
    if libc.prctl(38, 1, None, 0, 0) != 0:  # PR_SET_NO_NEW_PRIVS
        return False
    return libc.prctl(22, 2, ctypes.cast(ctypes.byref(fprog), ctypes.c_void_p), 0, 0) == 0  # SECCOMP_MODE_FILTER


def _kernel_guard_probe() -> None:
    """Auto-test lancé par sandbox.py : filtre installé, réseau refusé, AF_UNIX permis, environnement du serveur
    illisible (argv[2] = pid du serveur d'exécution)."""
    import socket

    out = ["GUARD" if _kernel_net_guard() else "NOGUARD"]
    for fam in (socket.AF_INET, socket.AF_INET6):
        try:
            socket.socket(fam, socket.SOCK_STREAM).close()
            out.append("NET")
        except OSError:
            out.append("NONET")
    try:
        socket.socket(socket.AF_UNIX, socket.SOCK_STREAM).close()
        out.append("UNIX")
    except OSError:
        out.append("NOUNIX")
    try:
        with open(f"/proc/{sys.argv[2]}/environ", "rb") as f:
            f.read()
        out.append("ENV")
    except OSError:
        out.append("NOENV")
    print(" ".join(out))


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
    # Introspection : le code étudiant ne doit atteindre ni les cadres d'appel du harnais (nonce, tests cachés),
    # ni le hook lui-même (gc), ni lancer de fil d'exécution concurrent, ni tracer l'interpréteur.
    "sys._getframe", "sys._current_frames", "sys._current_exceptions", "gc.get_objects", "gc.get_referrers",
    "gc.get_referents", "sys.settrace", "sys.setprofile", "sys.monitoring", "_thread.start",
    "cpython.PyInterpreterState_", "code.__new__", "function.__new__",
)
# Événements portant un chemin : autorisés seulement dans les dossiers permis
_PATH_READ_EVENTS = frozenset({"os.listdir", "os.scandir", "glob.glob", "glob.glob/2", "os.chdir"})
_PATH_WRITE_EVENTS = frozenset({
    "os.remove", "os.rmdir", "os.rename", "os.replace", "os.mkdir", "os.chmod", "os.chown", "os.link", "os.symlink",
    "os.truncate", "os.utime", "shutil.rmtree", "shutil.move", "shutil.copyfile", "shutil.copytree", "shutil.chown",
    "shutil.make_archive", "shutil.unpack_archive",
})
_WRITE_FLAGS = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_APPEND | os.O_TRUNC
# Attributs qui mènent à un cadre d'appel ou à du bytecode (« object.__getattr__ ») : réservés au harnais.
_FRAME_ATTRS = frozenset({"tb_frame", "gi_frame", "cr_frame", "ag_frame", "f_code", "__code__", "gi_code",
                          "cr_code", "ag_code"})


def _install_audit_hook(workdir: str):
    """Garde-fou irrévocable : le code de l'étudiant ne lit que son dossier et la bibliothèque Python,
    n'écrit que dans son dossier, et n'a ni réseau, ni processus, ni ctypes, ni accès aux cadres d'appel.

    Toutes les règles sont capturées dans la fermeture du hook (et non dans des variables globales que le code
    étudiant pourrait modifier via « import __main__ »). Le hook n'est référencé nulle part ailleurs : sans gc ni
    cadres d'appel, le code étudiant ne peut pas l'atteindre.

    Renvoie student_line(exc, chemin) : seule fonction autorisée à parcourir les cadres d'une trace d'erreur
    (pour donner le numéro de ligne du fichier de l'étudiant). Elle n'appelle aucun code Python modifiable.
    Aucun cadre ni objet du harnais ne doit être rendu atteignable par le code étudiant.
    """
    import types

    abspath, normcase, fsdecode, sep = os.path.abspath, os.path.normcase, os.fsdecode, os.sep
    deny_prefixes, read_events, write_events = _DENY_PREFIXES, _PATH_READ_EVENTS, _PATH_WRITE_EVENTS
    frame_attrs, write_flags = _FRAME_ATTRS, _WRITE_FLAGS
    tb_type, exc_tb = types.TracebackType, BaseException.__traceback__.__get__
    trusted = [False]  # vrai uniquement pendant student_line (aucun fil concurrent possible : threads refusés)

    def norm(p):  # opérations purement textuelles : aucun événement d'audit déclenché
        return normcase(abspath(p))

    work = norm(workdir)
    read_roots = tuple({norm(p) for p in (workdir, sys.prefix, sys.base_prefix, sys.exec_prefix) if p})
    devnull = norm(os.devnull)

    def inside(path, roots) -> bool:
        if isinstance(path, int) or path is None:
            return True  # descripteur déjà ouvert
        try:
            p = norm(fsdecode(path))
        except (TypeError, ValueError):
            return False
        return p == devnull or any(p == r or p.startswith(r + sep) for r in roots)

    def hook(event, args):
        if event == "sys._getframemodulename":
            return  # nom de module seulement (namedtuple, Enum, NamedTuple…) : aucun cadre exposé
        if event == "object.__getattr__":
            if len(args) > 1 and args[1] in frame_attrs and not trusted[0]:
                raise PermissionError("Cette opération est interdite dans l'environnement d'exécution.")
            return
        if event.startswith(deny_prefixes):
            raise PermissionError("Cette opération est interdite dans l'environnement d'exécution.")
        if event == "open":
            path, mode, flags = (tuple(args) + (None, None, None))[:3]
            writing = (isinstance(mode, str) and any(c in mode for c in "wax+")) or (
                isinstance(flags, int) and flags & write_flags)
            if not inside(path, (work,) if writing else read_roots):
                raise PermissionError("Accès refusé : seuls les fichiers de ton dossier d'exercice sont accessibles.")
        elif event in read_events:
            if args and not inside(args[0], read_roots):
                raise PermissionError("Accès refusé : seuls les fichiers de ton dossier d'exercice sont accessibles.")
        elif event in write_events:
            if any(isinstance(a, (str, bytes, os.PathLike)) and not inside(a, (work,)) for a in args):
                raise PermissionError("Accès refusé : seuls les fichiers de ton dossier d'exercice sont modifiables.")

    def student_line(exc, student_path):
        if type(student_path) is not str or not isinstance(exc, BaseException):
            return None  # aucun objet étudiant (__eq__ piégé…) ne doit s'exécuter pendant le parcours
        tb = exc_tb(exc)  # descripteur C : une classe d'exception étudiante ne peut pas le détourner
        line = None
        trusted[0] = True
        try:
            while type(tb) is tb_type:
                if tb.tb_frame.f_code.co_filename == student_path:
                    line = tb.tb_lineno
                tb = tb.tb_next
        finally:
            trusted[0] = False
        return line if type(line) is int else None

    sys.addaudithook(hook)
    return student_line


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
    line = _LINE[0](exc, student_path) if _LINE else None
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


# ------------------------------------------------------------------ mini-module « pytest »
def _install_mini_pytest() -> None:
    """Même sous-ensemble que le harnais du navigateur (raises, approx, mark.parametrize, param, fail, skip).

    Le vrai pytest n'est pas installé en production et, ici, il ne pourrait pas s'importer : il inspecte les cadres
    d'appel, interdits au code chargé après le hook d'audit."""
    import re
    import types

    class Failed(AssertionError):
        pass

    class Skipped(Exception):
        pass

    class _Raises:
        def __init__(self, exc, match=None):
            self.exc, self.match, self.value = exc, match, None

        def __enter__(self):
            return self

        def __exit__(self, et, ev, tb):
            if et is None:
                name = getattr(self.exc, "__name__", str(self.exc))
                raise Failed(f"{name} attendue mais non levée")
            if not issubclass(et, self.exc):
                return False
            if self.match and not re.search(self.match, str(ev)):
                raise Failed(f"Message inattendu : {ev}")
            self.value = ev
            return True

    class _Approx:
        def __init__(self, expected, rel=1e-6, abs=1e-12):
            self.expected, self.rel, self.abs = expected, rel, abs

        def __eq__(self, other):
            try:
                return builtins_abs(other - self.expected) <= max(self.rel * builtins_abs(self.expected), self.abs)
            except TypeError:
                return False

        def __repr__(self):
            return f"approx({self.expected!r})"

    builtins_abs = abs

    class _MarkInfo:
        def __init__(self, name, args, kwargs):
            self.name, self.args, self.kwargs = name, args, kwargs

    class _Mark:
        def __getattr__(self, name):
            def mark(*args, **kwargs):
                if name != "parametrize" and len(args) == 1 and callable(args[0]) and not kwargs:
                    return args[0]  # @pytest.mark.slow sans argument

                def deco(fn):
                    fn.pytestmark = [*getattr(fn, "pytestmark", []), _MarkInfo(name, args, kwargs)]
                    return fn
                return deco
            return mark

    class _Param:
        def __init__(self, *values, **_kw):
            self.values = values

    def fail(msg=""):
        raise Failed(msg)

    def skip(msg=""):
        raise Skipped(msg)

    mod = types.ModuleType("pytest")
    mod.raises, mod.approx, mod.mark, mod.param = _Raises, _Approx, _Mark(), _Param
    mod.fail, mod.skip, mod.Failed, mod.Skipped = fail, skip, Failed, Skipped
    sys.modules["pytest"] = mod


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


def _arities(tree: ast.Module) -> dict[str, int]:
    """Nombre de paramètres de chaque fonction de test, lu dans l'AST du fichier de test.

    (inspect.signature lirait __code__, interdit par le hook d'audit une fois le code étudiant chargé.)"""
    def count(fn: ast.FunctionDef | ast.AsyncFunctionDef) -> int:
        a = fn.args
        return len(a.posonlyargs) + len(a.args) + len(a.kwonlyargs)

    out: dict[str, int] = {}
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            out[node.name] = count(node)
        elif isinstance(node, ast.ClassDef):
            for m in node.body:
                if isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    static = any(isinstance(d, ast.Name) and d.id == "staticmethod" for d in m.decorator_list)
                    out[f"{node.name}.{m.name}"] = count(m) - (0 if static else 1)
    return out


def _run_functions(ns, rows, student_path, arity):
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
            needed = arity.get(name, 0) - len(args)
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
    _run_functions(ns, rows, student_path, _arities(tree))
    return {"status": "completed", "tests": rows}


class StudentValueError(TypeError):
    """Valeur renvoyée par le code étudiant que la correction refuse de comparer."""


def _harden_student(mod):
    """Audit R1 : une fonction étudiante ne doit pas pouvoir renvoyer un objet « égal à tout ».

    Chaque fonction, méthode et attribut lu sur un objet de l'étudiant passe par check() :
    - valeurs simples (nombres, textes, None, listes, tuples, ensembles, dictionnaires…) : contenu vérifié ;
    - types natifs (écrits en C) : leur comparaison est sûre ;
    - objets des classes de l'étudiant : comparés à des valeurs témoins tirées au hasard ; un objet qui se dit
      égal à l'une d'elles est refusé.
    Renvoie changed() : vrai si le code étudiant a ensuite remplacé une des fonctions enveloppées.
    """
    heap_flag = 1 << 9  # Py_TPFLAGS_HEAPTYPE : classe définie en Python (et non type natif)
    scalars = (type(None), bool, int, float, complex, str, bytes, range)
    seqs, maps = (list, tuple, set, frozenset), (dict,)
    trusted_heap = {fractions.Fraction, decimal.Decimal, collections.OrderedDict, collections.Counter,
                    collections.defaultdict, collections.deque, datetime.date, datetime.datetime,
                    datetime.time, datetime.timedelta}
    fn_types = (types.FunctionType, types.MethodType)
    rng = random.Random()
    hardened: set = set()
    wrapped: list = []  # (dictionnaire, clé, enveloppe) : pour changed()
    is_wrapper = set()

    def refuse(detail):
        raise StudentValueError("Valeur renvoyée refusée par la correction : " + detail)

    def sentinels():
        letters = "abcdefghijklmnopqrstuvwxyz"
        pool = [object(), rng.randint(-10**6, 10**6), rng.random() * 1000 - 500,
                "".join(rng.choice(letters) for _ in range(rng.randint(3, 8))), [], None, ()]
        rng.shuffle(pool)
        return pool[: rng.randint(4, len(pool))]

    def check(v, depth=0):
        t = type(v)
        if t in scalars:
            return v
        if depth > 40:
            refuse("structure trop profonde.")
        if t in seqs:
            for x in v:
                check(x, depth + 1)
            return v
        if t in maps:
            for k, x in v.items():
                check(k, depth + 1)
                check(x, depth + 1)
            return v
        if t in fn_types:
            return guard(v)
        if t is types.GeneratorType:
            return (check(x, depth + 1) for x in v)
        if not (t.__flags__ & heap_flag):
            return v  # type natif : comparaison écrite en C, sûre
        if t not in trusted_heap:
            harden_class(t)
        for s in sentinels():
            try:
                fake = (v == s) is not False or (v != s) is not True
            except Exception:  # __eq__ naïf (s.x sur un objet quelconque) : pas une égalité truquée
                fake = False
            if fake:
                refuse(f"un objet {t.__name__} se déclare égal à n'importe quelle valeur.")
        if isinstance(v, (list, tuple, set, frozenset)):
            for x in v:
                check(x, depth + 1)
        elif isinstance(v, dict):
            for k, x in v.items():
                check(k, depth + 1)
                check(x, depth + 1)
        return v

    def guard(fn):
        if fn in is_wrapper:
            return fn

        @functools.wraps(fn)
        def w(*args, **kwargs):
            return check(fn(*args, **kwargs))
        is_wrapper.add(w)
        return w

    def put(d_owner, key, value):
        setattr(d_owner, key, value)
        wrapped.append((vars(d_owner), key, value))

    def harden_class(c):
        if c in hardened:
            return
        hardened.add(c)
        for name, val in list(vars(c).items()):
            if name.startswith("__") and name != "__init__":
                continue
            if isinstance(val, types.FunctionType):
                put(c, name, guard(val))
            elif isinstance(val, staticmethod):
                put(c, name, staticmethod(guard(val.__func__)))
            elif isinstance(val, classmethod):
                put(c, name, classmethod(guard(val.__func__)))
            elif isinstance(val, property):
                put(c, name, property(guard(val.fget) if val.fget else None, val.fset, val.fdel, val.__doc__))
        original = c.__getattribute__

        def getattribute(self, name):
            value = original(self, name)
            if name.startswith("__") and name.endswith("__"):
                return value
            return check(value)
        put(c, "__getattribute__", getattribute)

    for name, val in list(vars(mod).items()):
        if name.startswith("__"):
            continue
        if isinstance(val, types.FunctionType):
            put(mod, name, guard(val))
        elif isinstance(val, type) and val.__flags__ & heap_flag and val not in trusted_heap:
            harden_class(val)
        elif not isinstance(val, (types.ModuleType, type)):
            check(val)  # constantes du module (PI = …)

    def changed() -> bool:
        return any(d.get(k) is not w for d, k, w in wrapped)

    return changed


def _run(src: str, modname: str, workdir: str) -> dict:
    student_path = os.path.join(workdir, modname + ".py")
    with open(student_path, encoding="utf-8") as f:
        code = f.read()
    try:
        compile(code, student_path, "exec")
    except SyntaxError as e:
        return {"status": "compile_error", "message": _short(f"SyntaxError: {e.msg} (ligne {e.lineno})"), "tests": []}
    try:
        changed = _harden_student(importlib.import_module(modname))
    except MemoryError:
        raise
    except BaseException as e:  # exit(), exceptions au chargement, constante truquée, etc.
        msg, _ = _describe_error(e, student_path)
        return {"status": "runtime_error", "message": msg, "tests": []}
    result = _run_tests(src, student_path)
    if _MEM_HIT["flag"]:
        return {"status": "memory_limit", "message": "Mémoire dépassée.", "tests": []}
    if changed():
        return {"status": "runtime_error", "tests": [],
                "message": "Ton code a remplacé ses propres fonctions pendant la correction : résultat refusé."}
    return result


def _tamper_guard():
    """Photographie l'environnement de correction AVANT le code étudiant ; renvoie une fonction qui dit s'il a
    été modifié (méthodes de unittest, du harnais ou du mini-pytest, fonctions natives remplacées…).

    Le code étudiant tourne dans le même interpréteur que les tests : il peut remplacer
    unittest.TestCase.assertEqual ou une fonction du harnais pour que tout « réussisse ». On ne peut pas
    l'empêcher ici, mais on le détecte : la note est alors refusée (audit E1). La fonction renvoyée et sa
    photographie restent dans les variables locales de main(), hors de portée du code étudiant."""
    import builtins

    watched = [vars(builtins), globals(), vars(unittest), vars(unittest.case), vars(unittest.result),
               vars(unittest.TestCase), vars(unittest.TestResult), vars(_Rec), vars(sys.modules["pytest"]),
               vars(ast), vars(json), vars(json.encoder), vars(io)]
    watched += [vars(v) for v in list(vars(sys.modules["pytest"]).values()) if isinstance(v, type)]
    # Références natives capturées maintenant : le code étudiant ne peut plus les remplacer pour nous tromper.
    size, missing = len, object()
    snapshot = [(d, d.get, list(d.items())) for d in watched]  # d.get : méthode native liée à ce dictionnaire
    mods = sys.modules
    names = ("unittest", "unittest.case", "unittest.result", "pytest", "json", "json.encoder", "ast", "io",
             "builtins")
    mods_get = mods.get
    before = [(n, mods_get(n)) for n in names]

    def tampered() -> bool:
        for d, get, items in snapshot:
            if size(d) != size(items):
                return True
            for key, value in items:
                if get(key, missing) is not value:
                    return True
        for n, m in before:
            if m is not None and mods_get(n, missing) is not m:
                return True
        return False

    return tampered


def main() -> None:
    if sys.argv[1] == "--kernel-guard-probe":
        _kernel_guard_probe()
        return
    workdir, modname, tpath, mem_mb, cpu_s, out_limit = sys.argv[1:7]
    # Filtre noyau exigé par sandbox.py (vérifié au démarrage) : sans lui, aucune exécution du code étudiant.
    if os.environ.get("TEK_KERNEL_GUARD") == "1" and not _kernel_net_guard():
        os._exit(70)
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
    # assertRaises nettoie les cadres de la trace (tb_frame) : sans objet ici, le processus meurt à la fin.
    traceback.clear_frames = lambda tb: None
    _install_mini_pytest()
    _LINE.append(_install_audit_hook(workdir))
    try:
        tampered = _tamper_guard()  # après le hook : la photographie inclut l'état final du harnais
    except Exception:
        def tampered() -> bool:  # photographie impossible : on refuse plutôt que de noter à l'aveugle
            return True
    del raw  # le contenu des tests ne reste que dans les cadres d'appel, inaccessibles au code étudiant
    try:
        result = _run(src, modname, workdir)
    except MemoryError:
        result = {"status": "memory_limit", "message": "Mémoire dépassée.", "tests": []}
    except BaseException as e:
        result = {"status": "runtime_error", "message": _short(f"{type(e).__name__}: {e}"), "tests": []}
    if tampered():
        result = {"status": "runtime_error", "tests": [],
                  "message": "Ton code a modifié l'environnement de correction (unittest, pytest ou fonctions "
                             "natives) : résultat refusé."}
    result["stdout"] = cap.getvalue()[:8000]
    result["stdout_truncated"] = cap.truncated or cap.size > 8000
    try:
        real_out.write(nonce + json.dumps(result) + "\n")
        real_out.flush()
    finally:
        os._exit(0)  # évite que des threads ou atexit de l'étudiant prolongent le processus


if __name__ == "__main__":
    main()
