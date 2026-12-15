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
    if _ISO["on"]:  # erreur rapportée par le processus exécutant (numéro de ligne déjà calculé là-bas)
        line = getattr(exc, "_tek_line", None)
    else:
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


# ------------------------------------------------------------------ correction isolée (audit E1)
# Exercices à fonctions simples : le code de l'étudiant tourne dans un processus « exécutant » séparé. Le processus
# « correcteur » (celui-ci) garde les tests, le nonce et la ligne de résultat ; il n'importe jamais le module de
# l'étudiant. Seules des valeurs simples (nombres, textes, listes, tuples, ensembles, dictionnaires…) traversent le
# tube : un objet « égal à tout » ou une modification de unittest dans l'exécutant ne peut donc plus fausser la note.
# Les exercices « Objets » (classes de l'étudiant, capture de sortie, mocks…) restent corrigés dans le même processus,
# avec la détection existante (_harden_student, _tamper_guard).

_ISO = {"on": False, "fallback": False, "dead": False}
_MAX_FRAME = 8 * 1024 * 1024
_MAX_NODES = 200_000
_MAX_GEN = 10_000
# Noms qui, dans un fichier de test, supposent un accès direct aux objets de l'étudiant ou à sa sortie.
_ISO_BLOCK = frozenset({
    "capsys", "capfd", "capsysbinary", "capfdbinary", "monkeypatch", "redirect_stdout", "redirect_stderr",
    "patch", "mock", "Mock", "MagicMock", "stdout", "stderr", "stdin", "input", "builtins", "__builtins__",
    "StringIO", "contextlib", "inspect", "importlib", "reload", "setattr", "delattr", "__dict__", "globals",
    "vars", "modules", "getsource", "signature", "__code__", "__wrapped__", "__globals__",
})


class _NotPlain(Exception):
    pass


class _IsoFallback(BaseException):
    """Le test de l'enseignant passe une valeur non transmissible (lambda, objet…) : correction dans le même processus."""


class _RunnerGone(BaseException):
    """Processus exécutant arrêté ou réponse illisible (BaseException : aucun « except Exception » ne l'avale)."""


def _enc(v, fnref=None, budget=None, depth=0):
    """Valeur simple -> JSON balisé. Types exacts seulement : une sous-classe (int, list…) de l'étudiant est refusée."""
    if budget is None:
        budget = [_MAX_NODES]
    budget[0] -= 1
    if budget[0] < 0 or depth > 60:
        raise _NotPlain("valeur trop grande ou trop profonde")
    t = type(v)
    if v is None or t is bool or t is int or t is str or t is float:
        return v
    if t is list:
        return [_enc(x, fnref, budget, depth + 1) for x in v]
    tags = {tuple: "$t", set: "$s", frozenset: "$z"}
    if t in tags:
        return {tags[t]: [_enc(x, fnref, budget, depth + 1) for x in v]}
    if t is dict:
        return {"$d": [[_enc(k, fnref, budget, depth + 1), _enc(x, fnref, budget, depth + 1)] for k, x in v.items()]}
    if t is bytes:
        return {"$b": v.hex()}
    if t is complex:
        return {"$c": [v.real, v.imag]}
    if t is range:
        return {"$r": [v.start, v.stop, v.step]}
    if fnref is not None:
        ref = fnref(v)
        if ref is not None:
            return {"$fn": ref}
    raise _NotPlain(t.__name__)


def _dec(v, fnres=None, depth=0):
    if depth > 70:
        raise ValueError("profondeur")
    t = type(v)
    if v is None or t is bool or t is int or t is str or t is float:
        return v
    if t is list:
        return [_dec(x, fnres, depth + 1) for x in v]
    if t is not dict or len(v) != 1:
        raise ValueError("valeur inconnue")
    (tag, x), = v.items()
    if tag == "$t":
        return tuple(_dec(i, fnres, depth + 1) for i in x)
    if tag == "$s":
        return {_dec(i, fnres, depth + 1) for i in x}
    if tag == "$z":
        return frozenset(_dec(i, fnres, depth + 1) for i in x)
    if tag == "$d":
        return {_dec(k, fnres, depth + 1): _dec(i, fnres, depth + 1) for k, i in x}
    if tag == "$b" and type(x) is str:
        return bytes.fromhex(x)
    if tag == "$c":
        return complex(float(x[0]), float(x[1]))
    if tag == "$r":
        return range(int(x[0]), int(x[1]), int(x[2]))
    if tag == "$fn" and type(x) is str and fnres is not None:
        return fnres(x)
    raise ValueError("balise inconnue")


def _send(fd: int, obj) -> None:
    data = json.dumps(obj).encode("utf-8")
    if len(data) > _MAX_FRAME:
        raise _NotPlain("valeur trop volumineuse")
    data = len(data).to_bytes(4, "big") + data
    while data:
        n = os.write(fd, data)
        data = data[n:]


def _recv(fd: int):
    def exact(n):
        buf = b""
        while len(buf) < n:
            chunk = os.read(fd, n - len(buf))
            if not chunk:
                raise _RunnerGone()
            buf += chunk
        return buf

    size = int.from_bytes(exact(4), "big")
    if size > _MAX_FRAME:
        raise _RunnerGone()
    return json.loads(exact(size).decode("utf-8"))


def _isolation_eligible(src: str, modname: str) -> bool:
    """Lecture statique du fichier de test : peut-on le corriger sans jamais toucher aux objets de l'étudiant ?"""
    import builtins

    try:
        tree = ast.parse(src)
    except (SyntaxError, ValueError, RecursionError, MemoryError):
        return False
    aliases, star, local = set(), False, set(dir(builtins))
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            mod = node.module or ""
            if node.level or mod.startswith(modname + "."):
                return False
            for a in node.names:
                if mod == modname:
                    if a.name == "*":
                        star = True
                    elif a.name[:1].isupper():
                        return False  # classe de l'étudiant : exercice « Objets »
                if a.name in _ISO_BLOCK or mod.split(".")[0] in _ISO_BLOCK:
                    return False
                local.add(a.asname or a.name)
        elif isinstance(node, ast.Import):
            for a in node.names:
                if a.name == modname:
                    aliases.add(a.asname or a.name)
                elif a.name.startswith(modname + ".") or a.name.split(".")[0] in _ISO_BLOCK:
                    return False
                local.add((a.asname or a.name).split(".")[0])
        elif isinstance(node, ast.Attribute):
            if node.attr in _ISO_BLOCK:
                return False
            if isinstance(node.value, ast.Name) and node.value.id in aliases and node.attr[:1].isupper():
                return False
        elif isinstance(node, ast.Name):
            if node.id in _ISO_BLOCK:
                return False
            if not isinstance(node.ctx, ast.Load):
                local.add(node.id)
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            local.add(node.name)
            if not isinstance(node, ast.ClassDef):
                for p in node.args.posonlyargs + node.args.args + node.args.kwonlyargs:
                    if p.arg in _ISO_BLOCK:
                        return False  # fixture pytest (capsys, monkeypatch…)
                    local.add(p.arg)
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Call):
            return False  # f(1)(2) : l'étudiant renvoie une fonction
        elif isinstance(node, ast.ExceptHandler) and node.name:
            local.add(node.name)
    if star:  # from module import * : une majuscule inconnue du fichier de test vient de l'étudiant
        for node in ast.walk(tree):
            if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load) and node.id[:1].isupper() \
                    and node.id not in local:
                return False
    return True


def _runner_main(workdir: str, modname: str, mem_mb: str, cpu_s: str, out_limit: str) -> None:
    """Processus exécutant : charge le code de l'étudiant et répond aux appels du correcteur. N'a jamais vu les tests."""
    if os.environ.get("TEK_KERNEL_GUARD") == "1" and not _kernel_net_guard():
        os._exit(70)
    rfd, wfd = os.dup(0), os.dup(1)
    null = os.open(os.devnull, os.O_RDWR)
    os.dup2(null, 0)
    os.dup2(null, 1)
    os.dup2(null, 2)
    _set_limits(int(mem_mb), int(cpu_s))
    cap = _Capped(int(out_limit))
    sys.stdout = sys.stderr = cap
    sys.stdin = open(os.devnull)  # noqa: SIM115
    _block_dangerous()
    os.chdir(workdir)
    sys.path.insert(0, workdir)
    traceback.clear_frames = lambda tb: None
    _install_mini_pytest()
    line_of = _install_audit_hook(workdir)
    student_path = os.path.join(workdir, modname + ".py")
    import builtins

    natives = {n for n, o in vars(builtins).items() if isinstance(o, type) and issubclass(o, Exception)}

    def exc_msg(e):
        name = "RuntimeError"
        for k in type(e).__mro__:
            if k.__name__ in natives and getattr(builtins, k.__name__, None) is k:
                name = k.__name__
                break
        if isinstance(e, BaseException) and not isinstance(e, Exception):
            name, text = "RuntimeError", type(e).__name__
        else:
            try:
                text = _short(str(e))
            except BaseException:  # noqa: BLE001
                text = ""
        return {"k": "exc", "t": name, "m": text, "line": line_of(e, student_path)}

    def fnref(v):
        return None

    def materialize(v):
        if isinstance(v, types.GeneratorType):
            out = []
            for x in v:
                out.append(x)
                if len(out) > _MAX_GEN:
                    raise _NotPlain("générateur trop long")
            return {"$g": _enc(out)}
        return _enc(v, fnref)

    try:
        mod = importlib.import_module(modname)
    except BaseException as e:  # noqa: BLE001
        try:
            _send(wfd, exc_msg(e))
        finally:
            os._exit(0)

    def resolve(name):
        fn = getattr(mod, name)
        if not callable(fn):
            raise TypeError(name)
        return fn

    public = [n for n, o in list(vars(mod).items()) if not n.startswith("_")
              and not isinstance(o, (types.ModuleType, type))]
    _send(wfd, {"k": "ready", "all": public})
    while True:
        try:
            req = _recv(rfd)
        except BaseException:  # noqa: BLE001
            os._exit(0)
        op = req.get("op")
        try:
            if op == "out":
                resp = {"k": "out", "v": cap.getvalue()[:8000], "trunc": cap.truncated or cap.size > 8000}
            elif op == "get":
                name = req["name"]
                try:
                    v = getattr(mod, name)
                except AttributeError:
                    resp = {"k": "missing"}
                else:
                    if isinstance(v, (types.FunctionType, types.BuiltinFunctionType, functools.partial)):
                        resp = {"k": "fn"}
                    else:
                        try:
                            resp = {"k": "val", "v": _enc(v)}
                        except _NotPlain:
                            resp = {"k": "other", "t": type(v).__name__}
            elif op == "call":
                args = [_dec(a, resolve) for a in req["args"]]
                kwargs = {k: _dec(a, resolve) for k, a in req["kwargs"].items()}
                try:
                    ret = resolve(req["name"])(*args, **kwargs)
                    value = materialize(ret)
                    back = [_enc(a) if type(a) in (list, dict, set) else None for a in args]
                    resp = {"k": "ret", "v": value, "args": back}
                except _NotPlain as e:
                    resp = {"k": "bad", "m": str(e)}
                except BaseException as e:  # noqa: BLE001
                    resp = exc_msg(e)
            else:
                resp = {"k": "bad", "m": "requête inconnue"}
            _send(wfd, resp)
        except MemoryError:
            _send(wfd, {"k": "exc", "t": "MemoryError", "m": "", "line": None})
        except _NotPlain as e:
            _send(wfd, {"k": "bad", "m": str(e)})


def _nondumpable() -> None:
    """Le processus exécutant (même utilisateur) ne doit pas pouvoir lire la mémoire du correcteur (/proc/pid/mem)."""
    if sys.platform == "linux":
        import ctypes

        ctypes.CDLL(None).prctl(4, 0, 0, 0, 0)  # PR_SET_DUMPABLE = 0


def _run_isolated(src: str, modname: str, workdir: str, mem_mb: str, cpu_s: str, out_limit: str):
    """Renvoie le résultat, ou None si le fichier de test exige la correction dans le même processus."""
    import builtins
    import subprocess

    student_path = os.path.join(workdir, modname + ".py")
    with open(student_path, encoding="utf-8") as f:
        code = f.read()
    try:
        compile(code, student_path, "exec")
    except SyntaxError as e:
        return {"status": "compile_error", "message": _short(f"SyntaxError: {e.msg} (ligne {e.lineno})"), "tests": []}
    _nondumpable()
    # Lancé AVANT les limites du correcteur : RLIMIT_NPROC compte tous les processus de l'utilisateur (sur Render,
    # ceux du serveur aussi) et empêcherait ce fork. L'exécutant s'applique ensuite ses propres limites.
    try:
        proc = subprocess.Popen(
            [sys.executable, "-I", os.path.abspath(__file__), "--runner", workdir, modname, mem_mb, cpu_s, out_limit],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, cwd=workdir, close_fds=True,
            env=dict(os.environ),
        )
    except OSError:
        return None  # processus séparé impossible : correction dans le même processus, avec la détection
    _set_limits(int(mem_mb), int(cpu_s))
    assert proc.stdin is not None and proc.stdout is not None
    wfd, rfd = proc.stdin.fileno(), proc.stdout.fileno()
    natives = {n: o for n, o in vars(builtins).items() if isinstance(o, type) and issubclass(o, Exception)}
    stubs: dict[int, tuple] = {}
    _ISO["on"] = True

    def ask(req):
        if _ISO["dead"]:
            raise _RunnerGone()
        try:
            _send(wfd, req)
            resp = _recv(rfd)
        except (OSError, ValueError, _RunnerGone):
            _ISO["dead"] = True
            raise _RunnerGone() from None
        if type(resp) is not dict:
            _ISO["dead"] = True
            raise _RunnerGone()
        return resp

    def raise_remote(resp):
        if resp.get("k") == "bad":
            raise StudentValueError("Valeur renvoyée refusée par la correction : seules les valeurs simples "
                                    "(nombres, textes, listes, dictionnaires…) sont acceptées.")
        if resp.get("k") != "exc":
            _ISO["dead"] = True
            raise _RunnerGone()
        cls = natives.get(resp.get("t"), RuntimeError)
        exc = cls(str(resp.get("m", ""))[:MAX_MSG])
        line = resp.get("line")
        exc._tek_line = line if type(line) is int else None
        if cls is MemoryError:
            _MEM_HIT["flag"] = True
        raise exc

    def fnref(v):
        s = stubs.get(id(v))
        return s[0] if s and s[1] is v else None

    def encode_arg(v):
        try:
            return _enc(v, fnref)
        except _NotPlain:
            _ISO["fallback"] = True
            raise _IsoFallback() from None

    def stub(name):
        def call(*args, **kwargs):
            if _ISO["fallback"]:
                raise _IsoFallback()
            resp = ask({"op": "call", "name": name, "args": [encode_arg(a) for a in args],
                        "kwargs": {k: encode_arg(a) for k, a in kwargs.items()}})
            if resp.get("k") != "ret":
                raise_remote(resp)
            try:
                for a, b in zip(args, resp.get("args") or []):
                    if b is not None and type(a) in (list, dict, set):
                        nb = _dec(b)
                        if type(nb) is type(a):  # liste, dictionnaire ou ensemble modifié en place par l'étudiant
                            if type(a) is list:
                                a[:] = nb
                            else:
                                a.clear()
                                a.update(nb)
                v = resp.get("v")
                if type(v) is dict and set(v) == {"$g"}:
                    return iter(_dec(v["$g"]))
                return _dec(v)
            except (ValueError, TypeError, KeyError, IndexError):
                _ISO["dead"] = True
                raise _RunnerGone() from None
        call.__name__ = call.__qualname__ = name
        stubs[id(call)] = (name, call)
        return call

    class Proxy(types.ModuleType):
        def __getattr__(self, name):
            if name.startswith("__"):
                raise AttributeError(name)
            resp = ask({"op": "get", "name": name})
            kind = resp.get("k")
            if kind == "fn":
                return stub(name)
            if kind == "val":
                try:
                    return _dec(resp.get("v"))
                except (ValueError, TypeError):
                    _ISO["dead"] = True
                    raise _RunnerGone() from None
            if kind == "other":  # objet non simple au niveau du module : exercice « Objets »
                _ISO["fallback"] = True
                raise _IsoFallback()
            raise AttributeError(f"module '{modname}' has no attribute '{name}'")

    try:
        try:
            first = _recv(rfd)
        except (OSError, ValueError, _RunnerGone):
            first = {}
        if type(first) is not dict:
            first = {}
        if first.get("k") != "ready":
            if first.get("k") == "exc":
                try:
                    raise_remote(first)
                except MemoryError:
                    raise
                except BaseException as e:  # noqa: BLE001
                    msg, _ = _describe_error(e, student_path)
                    return {"status": "runtime_error", "message": msg, "tests": []}
            raise _RunnerGone()
        proxy = Proxy(modname)
        proxy.__file__ = student_path
        proxy.__all__ = [n for n in first.get("all", []) if type(n) is str]  # type: ignore[attr-defined]
        sys.modules[modname] = proxy
        result = _run_tests(src, student_path)
        if _ISO["fallback"]:
            return None
        if _ISO["dead"]:
            raise _RunnerGone()
        if _MEM_HIT["flag"]:
            return {"status": "memory_limit", "message": "Mémoire dépassée.", "tests": []}
        out = ask({"op": "out"})
        result["runner_stdout"] = str(out.get("v", ""))[:8000]
        result["runner_truncated"] = bool(out.get("trunc"))
        return result
    except _IsoFallback:
        return None
    except _RunnerGone:
        if _ISO["fallback"]:
            return None
        import signal

        try:
            rc = proc.wait(timeout=0.2)
        except subprocess.TimeoutExpired:
            proc.kill()
            rc = proc.wait()
        if rc == -signal.SIGXCPU:
            return {"status": "timeout", "message": "Temps limite dépassé : boucle infinie ?", "tests": []}
        return {"status": "runtime_error", "message": "Le programme s'est arrêté de façon inattendue.", "tests": []}
    finally:
        _ISO["on"] = False
        sys.modules.pop(modname, None)
        if proc.poll() is None:
            proc.kill()
        proc.wait()


def main() -> None:
    if sys.argv[1] == "--kernel-guard-probe":
        _kernel_guard_probe()
        return
    if sys.argv[1] == "--runner":
        _runner_main(*sys.argv[2:7])
        return
    workdir, modname, tpath, mem_mb, cpu_s, out_limit = sys.argv[1:7]
    # Priorité CPU basse (hérité par le processus exécutant) : une boucle infinie d'étudiant ne ralentit pas l'API.
    try:
        os.nice(10)
    except OSError:
        pass
    # Filtre noyau exigé par sandbox.py (vérifié au démarrage) : sans lui, aucune exécution du code étudiant.
    if os.environ.get("TEK_KERNEL_GUARD") == "1" and not _kernel_net_guard():
        os._exit(70)
    with open(tpath, encoding="utf-8") as f:
        raw = f.read()
    os.remove(tpath)  # BR-040 : effacé AVANT l'exécution du code de l'étudiant
    nonce, _, src = raw.partition("\n")
    real_out = os.fdopen(os.dup(1), "w", encoding="utf-8")
    cap = _Capped(int(out_limit))
    sys.stdout = sys.stderr = cap
    sys.stdin = open(os.devnull)
    os.chdir(workdir)
    # assertRaises nettoie les cadres de la trace (tb_frame) : sans objet ici, le processus meurt à la fin.
    traceback.clear_frames = lambda tb: None
    _install_mini_pytest()
    iso = None
    if sys.platform == "linux" and _isolation_eligible(src, modname):
        try:
            iso = _run_isolated(src, modname, workdir, mem_mb, cpu_s, out_limit)
        except MemoryError:
            iso = {"status": "memory_limit", "message": "Mémoire dépassée.", "tests": []}
        except BaseException as e:
            iso = {"status": "runtime_error", "message": _short(f"{type(e).__name__}: {e}"), "tests": []}
        if iso is None:  # le test exige un accès direct aux objets de l'étudiant : correction dans ce processus
            _MEM_HIT["flag"] = False
            cap.parts.clear()
            cap.size, cap.truncated = 0, False
    if iso is not None:
        stdout = iso.pop("runner_stdout", "") + cap.getvalue()
        iso["stdout"] = stdout[:8000]
        iso["stdout_truncated"] = bool(iso.pop("runner_truncated", False)) or cap.truncated or len(stdout) > 8000
        iso["isolated"] = True
        try:
            real_out.write(nonce + json.dumps(iso) + "\n")
            real_out.flush()
        finally:
            os._exit(0)
    _set_limits(int(mem_mb), int(cpu_s))
    _block_dangerous()
    sys.path.insert(0, workdir)  # jamais avant : le correcteur isolé ne doit importer aucun fichier de l'étudiant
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
