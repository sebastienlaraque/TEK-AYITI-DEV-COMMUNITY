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
import collections.abc
import copy
import datetime
import decimal
import fractions
import functools
import importlib
import io
import json
import math
import operator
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


# Landlock (noyau Linux ≥ 5.13, sans privilège) : le code étudiant ne peut plus écrire, créer, supprimer ni renommer
# de fichier hors de son dossier d'exécution (audit P4). Sur Render, il tourne sous le même compte que Django :
# sans ce verrou, seul le hook d'audit Python l'empêchait de modifier le code ou l'environnement du serveur.
# Lecture et exécution sont aussi verrouillées (revue du 2026-12-18) : hors du dossier de l'exécution, seuls
# l'installation de Python, les bibliothèques du système et le harnais lui-même restent lisibles. Le code de
# l'application, ses fichiers et ceux des autres exécutions ne le sont plus, même si le hook d'audit était contourné.
_LL_CREATE, _LL_ADD_RULE, _LL_RESTRICT = 444, 445, 446  # mêmes numéros sur x86_64 et aarch64
_LL_EXECUTE, _LL_WRITE_FILE, _LL_READ_FILE, _LL_READ_DIR, _LL_TRUNCATE = 1 << 0, 1 << 1, 1 << 2, 1 << 3, 1 << 14
_LL_READ = _LL_EXECUTE | _LL_READ_FILE | _LL_READ_DIR
# Bibliothèques partagées (extensions C, ctypes), cache de l'éditeur de liens, fuseaux horaires.
_SYSTEM_READ_PATHS = ("/lib", "/lib64", "/usr/lib", "/usr/lib64", "/usr/local/lib", "/etc/ld.so.cache",
                      "/usr/share/zoneinfo", "/etc/localtime")


def _read_allowed_paths() -> list[str]:
    """Dossiers lisibles hors du dossier de l'exécution : Python et les bibliothèques, jamais l'application.
    Un dossier qui contiendrait l'application (racine, dossier parent du dépôt) est écarté."""
    harness = os.path.realpath(__file__)
    app_root = os.path.dirname(os.path.dirname(os.path.dirname(harness)))  # racine du dépôt (executor/..)
    candidates = [sys.prefix, sys.base_prefix, sys.exec_prefix, sys.base_exec_prefix,
                  os.path.dirname(sys.executable), os.path.dirname(os.path.realpath(sys.executable)),
                  *_SYSTEM_READ_PATHS]
    out: list[str] = []
    for path in candidates:
        if not path or not os.path.exists(path):
            continue
        real = os.path.realpath(path)
        if os.path.isdir(real) and (app_root + os.sep).startswith(real.rstrip(os.sep) + os.sep):
            continue  # ce dossier contient l'application : jamais lisible en entier
        if real not in out:
            out.append(real)
    return out
_LL_WRITE_V1 = (1 << 1) | (1 << 4) | (1 << 5) | (1 << 6) | (1 << 7) | (1 << 8) | (1 << 9) | (1 << 10) | (1 << 11) \
    | (1 << 12)  # écrire, supprimer (dossier, fichier), créer (car., dossier, fichier, socket, fifo, bloc, lien)
_LL_REFER = 1 << 13  # ABI 2 : déplacer ou lier un fichier entre dossiers


def _landlock_fs(workdir: str) -> bool:
    """Installe le verrou Landlock. Renvoie False si le noyau ne le permet pas (rien n'est alors restreint)."""
    if sys.platform != "linux":
        return False
    import ctypes

    libc = ctypes.CDLL(None, use_errno=True)
    libc.syscall.restype = ctypes.c_long
    abi = libc.syscall(_LL_CREATE, None, ctypes.c_size_t(0), ctypes.c_uint32(1))  # LANDLOCK_CREATE_RULESET_VERSION
    if abi < 1:
        return False
    handled = _LL_WRITE_V1 | _LL_READ | (_LL_REFER if abi >= 2 else 0) | (_LL_TRUNCATE if abi >= 3 else 0)

    class RulesetAttr(ctypes.Structure):
        _fields_ = [("handled_access_fs", ctypes.c_uint64)]

    class PathBeneath(ctypes.Structure):
        _pack_ = 1
        _fields_ = [("allowed_access", ctypes.c_uint64), ("parent_fd", ctypes.c_int32)]

    attr = RulesetAttr(handled)
    ruleset = libc.syscall(_LL_CREATE, ctypes.byref(attr), ctypes.c_size_t(ctypes.sizeof(attr)), ctypes.c_uint32(0))
    if ruleset < 0:
        return False
    try:
        file_rights = _LL_WRITE_FILE | _LL_READ_FILE | (_LL_TRUNCATE if abi >= 3 else 0)
        rules: list[tuple[str, int]] = [(workdir, handled), (os.devnull, file_rights),
                                        (os.path.realpath(__file__), _LL_READ_FILE)]  # relancé pour l'exécutant
        if os.path.exists("/dev/urandom"):
            rules.append(("/dev/urandom", _LL_READ_FILE))
        for path in _read_allowed_paths():
            rules.append((path, _LL_READ if os.path.isdir(path) else _LL_READ_FILE | _LL_EXECUTE))
        for path, rights in rules:
            fd = os.open(path, os.O_PATH | os.O_CLOEXEC)
            try:
                rule = PathBeneath(rights, fd)
                if libc.syscall(_LL_ADD_RULE, ctypes.c_int(ruleset), ctypes.c_int(1), ctypes.byref(rule),
                                ctypes.c_uint32(0)) != 0:
                    return False
            finally:
                os.close(fd)
        if libc.prctl(38, 1, 0, 0, 0) != 0:  # PR_SET_NO_NEW_PRIVS (exigé par Landlock)
            return False
        return libc.syscall(_LL_RESTRICT, ctypes.c_int(ruleset), ctypes.c_uint32(0)) == 0
    finally:
        os.close(ruleset)


def _landlock_probe() -> None:
    """Auto-test lancé par sandbox.py : verrou installé, écriture permise dans argv[2], refusée dans argv[3] ;
    lecture refusée hors du dossier de l'exécution (argv[3]/secret, créé par l'appelant)."""
    inside, outside = sys.argv[2], sys.argv[3]
    out = ["LANDLOCK" if _landlock_fs(inside) else "NOLANDLOCK"]
    for name, folder in (("IN", inside), ("OUT", outside)):
        try:
            with open(os.path.join(folder, "probe"), "w") as f:
                f.write("x")
            out.append(name + "OK")
        except OSError:
            out.append(name + "DENIED")
    try:
        with open(os.path.join(outside, "secret"), encoding="utf-8") as f:
            f.read()
        out.append("READOK")
    except OSError:
        out.append("READDENIED")
    print(" ".join(out))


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
# Le code de l'étudiant tourne dans un processus « exécutant » séparé. Le processus « correcteur » (celui-ci) garde les
# tests, le nonce et la ligne de résultat ; il n'importe ni n'exécute jamais le code de l'étudiant.
# Les objets de l'étudiant (instances, classes, fonctions, générateurs, exceptions…) restent dans l'exécutant : le
# correcteur n'en manipule que des mandataires, dont chaque opération (attribut, appel, opérateur, comparaison,
# itération…) devient une requête dans le tube. Seules des valeurs simples de type exact (nombres, textes, listes,
# tuples, ensembles, dictionnaires, Decimal, Fraction, dates…) traversent le tube et sont comparées ici, avec le code
# du correcteur. Une fonction de l'enseignant passée au code étudiant (lambda, mock…) reste ici : l'exécutant la rappelle
# par le tube. Modifier unittest, pytest ou le harnais dans l'exécutant ne peut donc plus fausser la note.
# Seuls quelques fichiers de test (introspection du code, fixtures pytest…) sont encore corrigés dans le même processus,
# avec la détection existante (_harden_student, _tamper_guard).

_ISO = {"on": False, "fallback": False, "dead": False, "trunc": False}
_MAX_FRAME = 8 * 1024 * 1024
_MAX_NODES = 200_000
# Noms qui, dans un fichier de test, exigent l'accès direct au code de l'étudiant (introspection, espaces de noms,
# fixtures pytest non prises en charge) : correction dans le même processus.
_ISO_BLOCK = frozenset({
    "capsys", "capfd", "capsysbinary", "capfdbinary", "monkeypatch", "inspect", "getsource", "signature",
    "__code__", "__wrapped__", "__globals__", "__closure__", "__defaults__", "__dict__", "vars", "globals", "locals",
    "modules", "importlib", "reload", "builtins", "__builtins__", "gc", "weakref", "pickle", "copyreg", "dataclasses",
    "asdict", "astuple", "fields", "is_dataclass",
})
# Erreurs de lecture d'un message de l'exécutant (données invalides, jamais une erreur de l'étudiant à rapporter).
_DATA_ERRORS = (ValueError, TypeError, KeyError, IndexError, ArithmeticError, RecursionError, AttributeError)


class _NotPlain(Exception):
    pass


class _IsoFallback(BaseException):
    """Le test de l'enseignant exige la correction dans le même processus (valeur non transmissible…)."""


class _RunnerGone(BaseException):
    """Processus exécutant arrêté ou réponse illisible (BaseException : aucun « except Exception » ne l'avale)."""


def _enc(v, other, budget=None, depth=0):
    """Valeur -> JSON balisé. Valeurs simples de type exact seulement ; le reste passe par other(v)
    (mandataire, rappel…) qui lève _NotPlain s'il ne sait pas le transmettre."""
    if budget is None:
        budget = [_MAX_NODES]
    budget[0] -= 1
    if budget[0] < 0 or depth > 60:
        raise _NotPlain("valeur trop grande ou trop profonde")
    t = type(v)
    if v is None or t is bool or t is int or t is str or t is float:
        return v

    def e(x):
        return _enc(x, other, budget, depth + 1)

    if t is list:
        return [e(x) for x in v]
    tags = {tuple: "$t", set: "$s", frozenset: "$z", collections.deque: "$q"}
    if t in tags:
        return {tags[t]: [e(x) for x in v]}
    if t is dict or t is collections.OrderedDict or t is collections.Counter:
        tag = "$d" if t is dict else "$od" if t is collections.OrderedDict else "$C"
        return {tag: [[e(k), e(x)] for k, x in v.items()]}
    if t is bytes:
        return {"$b": v.hex()}
    if t is complex:
        return {"$c": [v.real, v.imag]}
    if t is range:
        return {"$r": [v.start, v.stop, v.step]}
    if t is decimal.Decimal:
        return {"$dec": str(v)}
    if t is fractions.Fraction:
        return {"$fr": [v.numerator, v.denominator]}
    if t is datetime.timedelta:
        return {"$td": [v.days, v.seconds, v.microseconds]}
    if t is datetime.date:
        return {"$da": v.isoformat()}
    if t is datetime.datetime and v.tzinfo is None:
        return {"$dt": v.isoformat()}
    if t is datetime.time and v.tzinfo is None:
        return {"$ti": v.isoformat()}
    return other(v)


def _no_other(v):
    raise _NotPlain(type(v).__name__)


def _dec(v, other, depth=0):
    """JSON balisé -> valeur. other(balise, contenu) traite les balises propres à chaque côté du tube."""
    if depth > 70:
        raise ValueError("profondeur")
    t = type(v)
    if v is None or t is bool or t is int or t is str or t is float:
        return v

    def d(x):
        return _dec(x, other, depth + 1)

    if t is list:
        return [d(x) for x in v]
    if t is not dict or len(v) != 1:
        raise ValueError("valeur inconnue")
    (tag, x), = v.items()
    if tag in ("$t", "$s", "$z", "$q", "$d", "$od", "$C") and type(x) is not list:
        raise ValueError("valeur inconnue")
    if tag == "$t":
        return tuple(d(i) for i in x)
    if tag == "$s":
        return {d(i) for i in x}
    if tag == "$z":
        return frozenset(d(i) for i in x)
    if tag == "$q":
        return collections.deque(d(i) for i in x)
    if tag in ("$d", "$od", "$C"):
        pairs = [(d(k), d(i)) for k, i in x]
        return dict(pairs) if tag == "$d" else collections.OrderedDict(pairs) if tag == "$od" \
            else collections.Counter(dict(pairs))
    if tag == "$b" and type(x) is str:
        return bytes.fromhex(x)
    if tag == "$c":
        return complex(float(x[0]), float(x[1]))
    if tag == "$r":
        return range(int(x[0]), int(x[1]), int(x[2]))
    if tag == "$dec" and type(x) is str:
        return decimal.Decimal(x)
    if tag == "$fr" and type(x[0]) is int and type(x[1]) is int:
        return fractions.Fraction(x[0], x[1])
    if tag == "$td":
        return datetime.timedelta(days=int(x[0]), seconds=int(x[1]), microseconds=int(x[2]))
    if tag == "$da" and type(x) is str:
        return datetime.date.fromisoformat(x)
    if tag == "$dt" and type(x) is str:
        return datetime.datetime.fromisoformat(x)
    if tag == "$ti" and type(x) is str:
        return datetime.time.fromisoformat(x)
    return other(tag, x)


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


def _lookalikes(v, rng) -> list:
    """Valeurs témoins proches de la valeur attendue v (même type, même allure), toutes différentes de v.

    Audit R1 : comparé à un objet de l'étudiant, v est envoyé à l'exécutant mélangé à ces témoins, à une place tirée
    au hasard. Un objet (ou un exécutant truqué) qui se dit égal à un témoin est refusé ; pour tricher, il devrait
    deviner laquelle des valeurs (environ sept) est la vraie, à chaque comparaison. Protection probabiliste."""
    letters = "abcdefghijklmnopqrstuvwxyz"

    def word():
        return "".join(rng.choice(letters) for _ in range(rng.randint(3, 8)))

    def num():
        return rng.choice((rng.randint(-100, 100), rng.randint(-10**6, 10**6)))

    t = type(v)
    out: list = []
    if t is bool:
        out = [not v]
    elif t is int:
        out = [v + d for d in rng.sample((1, -1, 2, -2, 3, 5, -5, 10, -10, 50, 100, -100), 5)] + [v * 10 if v else 7]
    elif t is float:
        out = [v + d for d in rng.sample((1.0, -1.0, 2.5, -2.5, 10.0, -10.0, 0.5, -0.5, 100.0), 5)] + [v * 2 + 1]
    elif t is str:
        out = [v + rng.choice(letters), v + word(), v[:-1] if len(v) > 1 else word(), v[1:] if len(v) > 1 else word(),
               word().capitalize(), word() + " " + word()]
    elif t is list:
        out = [v + [num()], v[:-1] if v else [word()], v[::-1], [word()], v * 2 if v else [num(), num()]]
    elif t is tuple:
        out = [v + (num(),), v[:-1] if v else (word(),), v[::-1], (word(),), v * 2 if v else (num(), num())]
    elif t is dict:
        out = [{**v, word(): num()}, {word(): num()}, dict(list(v.items())[:-1]) if v else {num(): word()}]
    elif t in (set, frozenset):
        out = [t(v) | {num()}, t({word()}), t(list(v)[:-1]) if v else t({num(), num()})]
    out += [num(), word(), num()]
    keep: list = []
    for c in out:
        try:
            if isinstance(c, (int, float)) and isinstance(v, (int, float)) and abs(c - v) < 0.5:
                continue
            if c == v or any(type(k) is type(c) and k == c for k in keep):
                continue
        except Exception:  # noqa: BLE001, S112
            continue
        keep.append(c)
    rng.shuffle(keep)
    return keep


def _isolation_eligible(src: str, modname: str) -> bool:
    """Lecture statique du fichier de test : peut-il être corrigé sans jamais exécuter le code étudiant ici ?"""
    try:
        tree = ast.parse(src)
    except (SyntaxError, ValueError, RecursionError, MemoryError):
        return False
    import builtins

    student_names: set = set()
    bound = set(dir(builtins))
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            names = {a.asname or a.name for a in node.names}
            if node.module == modname:
                student_names |= names
            else:
                bound |= names
        elif isinstance(node, ast.Import):
            for a in node.names:
                (student_names if a.name == modname else bound).add((a.asname or a.name).split(".")[0])
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            bound.add(node.name)
        elif isinstance(node, ast.Name) and not isinstance(node.ctx, ast.Load):
            bound.add(node.id)
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef):
            test_case = any((isinstance(b, ast.Name) and b.id == "TestCase")
                            or (isinstance(b, ast.Attribute) and b.attr == "TestCase") for b in node.bases)
            if not test_case and not node.name.startswith("Test"):
                return False  # classe auxiliaire de l'enseignant (objet factice passé au code étudiant…)
            for b in node.bases:  # classe de l'enseignant dérivée d'une classe de l'étudiant
                root = b
                while isinstance(root, ast.Attribute):
                    root = root.value
                if isinstance(root, ast.Name) and (root.id in student_names or (
                        "*" in student_names and root.id not in bound)):
                    return False
        if isinstance(node, ast.ImportFrom):
            mod = node.module or ""
            if node.level or mod.startswith(modname + ".") or mod.split(".")[0] in _ISO_BLOCK:
                return False
            if any(a.name in _ISO_BLOCK for a in node.names):
                return False
        elif isinstance(node, ast.Import):
            if any(a.name.startswith(modname + ".") or a.name.split(".")[0] in _ISO_BLOCK for a in node.names):
                return False
        elif isinstance(node, ast.Attribute):
            if node.attr in _ISO_BLOCK:
                return False
        elif isinstance(node, ast.Name):
            if node.id in _ISO_BLOCK:
                return False
        elif isinstance(node, ast.arg):
            if node.arg in _ISO_BLOCK:
                return False  # fixture pytest (capsys, monkeypatch…)
        elif isinstance(node, ast.Constant) and isinstance(node.value, str):
            # patch("builtins.print") : la fonction remplacée doit être celle de l'exécutant. Seul input() est
            # relayé vers le correcteur (patch("builtins.input") fonctionne donc en isolation).
            if node.value.startswith("builtins.") and node.value != "builtins.input":
                return False
    return True


class _Fwd(io.TextIOBase):
    """Sortie de l'exécutant : bornée, et relayée au correcteur avec chaque message (ordre conservé)."""

    def __init__(self, limit: int):
        self.pending: list[str] = []
        self.size = 0
        self.limit = limit
        self.truncated = False

    def writable(self):
        return True

    def write(self, s):
        s = str(s)
        n = len(s)
        room = self.limit - self.size
        take = s[:room] if room > 0 else ""
        if take:
            self.pending.append(take)
            self.size += len(take)
        if len(take) < n:
            self.truncated = True
        return n

    def take(self) -> str:
        s = "".join(self.pending)
        self.pending.clear()
        return s


def _runner_main(workdir: str, modname: str, mem_mb: str, cpu_s: str, out_limit: str) -> None:
    """Processus exécutant : charge le code de l'étudiant et répond aux requêtes du correcteur. N'a jamais vu les
    tests. Ses objets restent ici ; le correcteur les désigne par un numéro (handle)."""
    if os.environ.get("TEK_KERNEL_GUARD") == "1" and not _kernel_net_guard():
        os._exit(70)
    # Verrou du système de fichiers exigé par sandbox.py s'il a été vérifié au démarrage (audit P4).
    if os.environ.get("TEK_LANDLOCK") == "1" and not _landlock_fs(workdir):
        os._exit(71)
    rfd, wfd = os.dup(0), os.dup(1)
    null = os.open(os.devnull, os.O_RDWR)
    os.dup2(null, 0)
    os.dup2(null, 1)
    os.dup2(null, 2)
    _set_limits(int(mem_mb), int(cpu_s))
    out, err = _Fwd(int(out_limit)), _Fwd(int(out_limit))
    sys.stdout, sys.stderr = out, err
    sys.stdin = open(os.devnull)  # noqa: SIM115
    _block_dangerous()
    os.chdir(workdir)
    sys.path.insert(0, workdir)
    traceback.clear_frames = lambda tb: None
    _install_mini_pytest()
    line_of = _install_audit_hook(workdir)
    student_path = os.path.join(workdir, modname + ".py")
    import builtins

    natives = {n: o for n, o in vars(builtins).items() if isinstance(o, type) and issubclass(o, BaseException)}
    objs: dict[int, object] = {}  # handle -> objet (référence forte : l'identité reste stable)
    hids: dict[int, int] = {}
    stubs: dict[int, object] = {}
    stub_gid: dict[int, tuple] = {}

    class _Abort(BaseException):
        pass

    def hid(o):
        h = hids.get(id(o))
        if h is None or objs.get(h) is not o:
            h = len(objs) + 1
            objs[h] = o
            hids[id(o)] = h
        return h

    def builtin_name(t):
        n = getattr(t, "__name__", None)
        return n if type(n) is str and getattr(builtins, n, None) is t else None

    def cinfo(t, depth=0):
        n = builtin_name(t)
        if n is not None:
            return {"x": n}
        if depth > 20:
            return {"x": "object"}
        return {"i": hid(t), "n": str(t.__name__)[:100], "b": [cinfo(b, depth + 1) for b in t.__bases__[:8]]}

    def r_other(v):
        s = stub_gid.get(id(v))
        if s is not None and s[1] is v:
            return {"$gcb": s[0]}
        if isinstance(v, type):
            n = builtin_name(v)
            return {"$ty": n} if n is not None else {"$k": cinfo(v)}
        return {"$h": [hid(v), cinfo(type(v))]}

    def renc(v):
        return _enc(v, r_other)

    def r_dec_other(tag, x):
        if tag == "$h" and type(x) is list and x and type(x[0]) is int:
            return objs[x[0]]
        if tag == "$ty" and type(x) is str and isinstance(getattr(builtins, x, None), type):
            return getattr(builtins, x)
        if tag == "$cb" and type(x) is int:
            return stub(x)
        if tag == "$it" and type(x) is int:
            return iterator(x)
        raise ValueError("balise inconnue")

    def rdec(v):
        return _dec(v, r_dec_other)

    def send(msg):
        o, e = out.take(), err.take()
        if o:
            msg["o"] = o
        if e:
            msg["e"] = e
        if out.truncated or err.truncated:
            msg["tr"] = True
        try:
            try:
                _send(wfd, msg)
            except _NotPlain:
                _send(wfd, {"k": "bad", "m": "valeur trop volumineuse"})
        except OSError:
            os._exit(0)

    def stub(gid):
        """Fonction de l'enseignant (lambda, mock…) : chaque appel est relayé au correcteur."""
        s = stubs.get(gid)
        if s is None:
            def s(*a, **kw):
                return call_grader({"k": "cb", "f": gid, "a": [renc(x) for x in a],
                                    "kw": {str(k): renc(x) for k, x in kw.items()}})
            stubs[gid] = s
            stub_gid[id(s)] = (gid, s)
        return s

    def iterator(gid):
        """Itérateur de l'enseignant : chaque élément est demandé au correcteur."""
        it = stubs.get(-gid)
        if it is None:
            def gen():
                while True:
                    try:
                        v = call_grader({"k": "next", "f": gid})
                    except StopIteration:
                        return
                    yield v
            it = stubs[-gid] = gen()
            stub_gid[id(it)] = (gid, it)
        return it

    def call_grader(msg):
        send(msg)
        rep = serve(True)
        op = rep.get("op")
        if op == "cbret":
            return rdec(rep.get("v"))
        if op == "cbexc":
            h = rep.get("h")
            if type(h) is int and isinstance(objs.get(h), BaseException):
                raise objs[h]  # type: ignore[misc]
            cls = natives.get(rep.get("t"), RuntimeError)
            try:
                exc = cls(str(rep.get("m", "")))
            except Exception:  # noqa: BLE001
                exc = RuntimeError(str(rep.get("m", "")))
            raise exc
        raise _Abort()

    def fwd_input(prompt=""):
        return call_grader({"k": "input", "p": str(prompt)[:2000]})

    builtins.input = fwd_input

    def exc_msg(e):
        if not isinstance(e, Exception):  # SystemExit, KeyboardInterrupt… : jamais propagées telles quelles
            return {"k": "exc", "t": "RuntimeError", "m": type(e).__name__, "line": line_of(e, student_path)}
        name = "RuntimeError"
        for k in type(e).__mro__:
            if natives.get(k.__name__) is k:
                name = k.__name__
                break
        try:
            text = _short(str(e))
        except BaseException:  # noqa: BLE001
            text = ""
        msg = {"k": "exc", "t": name, "m": text, "line": line_of(e, student_path)}
        if builtin_name(type(e)) is None:  # exception d'une classe de l'étudiant : le correcteur en reçoit un mandataire
            msg["h"] = [hid(e), cinfo(type(e))]
        try:
            msg["a"] = renc(list(e.args))
        except BaseException:  # noqa: BLE001, S110
            pass
        return msg

    def _exit(o, et=None, ev=None):
        if et is not None and not isinstance(ev, BaseException):
            try:
                ev = et(ev) if ev is not None else et()
            except BaseException:  # noqa: BLE001
                ev = None
        return type(o).__exit__(o, et, ev, None)

    ops = {
        "lt": operator.lt, "le": operator.le, "gt": operator.gt, "ge": operator.ge, "eq": operator.eq,
        "ne": operator.ne, "hash": hash, "bool": bool, "len": len, "iter": iter, "next": next,
        "contains": lambda o, x: x in o, "getitem": operator.getitem, "setitem": operator.setitem,
        "delitem": operator.delitem, "str": str, "repr": repr, "format": format, "int": int, "float": float,
        "complex": complex, "bytes": bytes, "index": operator.index, "abs": abs, "neg": operator.neg,
        "pos": operator.pos, "invert": operator.invert, "round": round, "trunc": math.trunc, "floor": math.floor,
        "ceil": math.ceil, "reversed": reversed, "enter": lambda o: type(o).__enter__(o), "exit": _exit,
        "copy": copy.copy, "deepcopy": copy.deepcopy, "divmod": divmod, "rdivmod": lambda o, x: divmod(x, o),
    }
    def reflected(f):
        return lambda o, x: f(x, o)

    for n in ("add", "sub", "mul", "matmul", "truediv", "floordiv", "mod", "pow", "lshift", "rshift", "and", "or",
              "xor"):
        f = getattr(operator, n + "_" if n in ("and", "or") else n)
        ops[n], ops["r" + n], ops["i" + n] = f, reflected(f), getattr(operator, "i" + n)

    def handle(req):
        op = req.get("op")
        try:  # lecture de la requête : une erreur ici n'est jamais celle de l'étudiant
            o = objs[req["h"]]
            if op == "get" or op == "del":
                name = req["n"]
                if type(name) is not str:
                    raise TypeError
            elif op == "set":
                name, value = req["n"], rdec(req["v"])
                if type(name) is not str:
                    raise TypeError
            elif op == "call":
                args = [rdec(a) for a in req["a"]]
                kwargs = {str(k): rdec(a) for k, a in req["kw"].items()}
            elif op == "op":
                fn = ops[req["o"]]
                args = [rdec(a) for a in req["a"]]
            elif op == "cmp":
                fn = operator.eq if req["o"] == "eq" else operator.ne
                args = [rdec(a) for a in req["a"]]
            else:
                return {"k": "bad", "m": "requête inconnue"}
        except MemoryError:
            raise
        except BaseException:  # noqa: BLE001
            return {"k": "bad", "m": "requête invalide"}
        try:
            if op == "get":
                return {"k": "ret", "v": renc(getattr(o, name))}
            if op == "set":
                setattr(o, name, value)
                return {"k": "ret", "v": None}
            if op == "del":
                delattr(o, name)
                return {"k": "ret", "v": None}
            if op == "call":
                ret = renc(o(*args, **kwargs))  # type: ignore[operator]
                back = [renc(a) if type(a) in (list, dict, set) else None for a in args]
                return {"k": "ret", "v": ret, "args": back}
            if op == "op":
                return {"k": "ret", "v": renc(fn(o, *args))}
            res = []
            for x in args:  # comparaisons avec témoins (R1) : chaque résultat séparément
                try:
                    res.append({"r": renc(fn(o, x))})
                except MemoryError:
                    raise
                except BaseException as e:  # noqa: BLE001
                    res.append({"x": exc_msg(e)})
            return {"k": "cmpr", "v": res}
        except MemoryError:
            raise
        except _NotPlain as e:
            return {"k": "bad", "m": str(e)}
        except BaseException as e:  # noqa: BLE001
            return exc_msg(e)

    def serve(wait_reply):
        while True:
            try:
                req = _recv(rfd)
            except BaseException:  # noqa: BLE001
                os._exit(0)
            if type(req) is not dict:
                os._exit(0)
            if req.get("op") in ("cbret", "cbexc", "cbfail"):
                if wait_reply:
                    return req
                os._exit(0)
            try:
                resp = handle(req)
            except MemoryError:
                resp = {"k": "exc", "t": "MemoryError", "m": "", "line": None}
            send(resp)

    try:
        mod = importlib.import_module(modname)
    except BaseException as e:  # noqa: BLE001
        try:
            send(exc_msg(e))
        finally:
            os._exit(0)
    public = [n for n, o in list(vars(mod).items()) if not n.startswith("_") and not isinstance(o, types.ModuleType)]
    send({"k": "ready", "m": hid(mod), "all": public})
    serve(False)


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
    types_by_name = {n: o for n, o in vars(builtins).items() if isinstance(o, type)}
    natives = {n: o for n, o in types_by_name.items() if issubclass(o, BaseException)}
    rng = random.Random()
    decoys: dict = {}
    pobj: dict[int, object] = {}  # handle -> mandataire (identité conservée : « is » fonctionne)
    pcls: dict[int, type] = {}
    ncls: dict[str, type] = {}
    gcbs: dict[int, object] = {}  # numéro -> fonction de l'enseignant appelable par l'exécutant
    gcb_ids: dict[int, tuple] = {}
    state: dict = {"mh": None, "mod": None}
    _ISO.update(on=True, fallback=False, dead=False, trunc=False)

    def gone():
        _ISO["dead"] = True
        return _RunnerGone()

    def fallback():
        _ISO["fallback"] = True
        return _IsoFallback()

    # ---------------------------------------------------------------- tube
    def flush(msg):
        """Sortie produite par l'étudiant depuis le dernier message : écrite sur la sortie courante du correcteur
        (que redirect_stdout ou patch("sys.stdout") de l'enseignant peuvent capturer)."""
        if msg.get("tr"):
            _ISO["trunc"] = True
        o, e = msg.get("o"), msg.get("e")
        try:
            if type(o) is str and o:
                sys.stdout.write(o)
            if type(e) is str and e:
                sys.stderr.write(e)
        except Exception:  # noqa: BLE001, S110
            pass

    def reply(rep):
        try:
            try:
                _send(wfd, rep)
            except _NotPlain:
                _send(wfd, {"op": "cbexc", "t": "ValueError", "m": "valeur trop volumineuse"})
        except OSError:
            raise gone() from None

    def wait():
        while True:
            try:
                msg = _recv(rfd)
            except (OSError, ValueError, _RunnerGone):
                raise gone() from None
            if type(msg) is not dict:
                raise gone()
            flush(msg)
            if msg.get("k") in ("cb", "input", "next"):
                serve_callback(msg)
                continue
            if _ISO["fallback"]:
                raise _IsoFallback()
            return msg

    def ask(req):
        if _ISO["dead"]:
            raise _RunnerGone()
        if _ISO["fallback"]:
            raise _IsoFallback()
        try:
            _send(wfd, req)
        except _NotPlain:
            raise ValueError("Valeur trop volumineuse pour le code de l'étudiant.") from None
        except OSError:
            raise gone() from None
        return wait()

    def own(o):
        return object.__getattribute__(o, "__dict__") if isinstance(o, _Obj) else None

    def exc_reply(e):
        d = own(e)
        if d is not None and type(d.get("_tek_h")) is int:
            return {"op": "cbexc", "h": d["_tek_h"]}
        name = "RuntimeError"
        for k in type(e).__mro__:
            if natives.get(k.__name__) is k:
                name = k.__name__
                break
        try:
            m = _short(str(e))
        except Exception:  # noqa: BLE001
            m = ""
        return {"op": "cbexc", "t": name, "m": m}

    def serve_callback(msg):
        """L'exécutant appelle une fonction de l'enseignant, ou input() (que l'enseignant a pu remplacer)."""
        try:
            if msg.get("k") == "input":
                fn, a, kw = builtins.input, [str(msg.get("p", ""))], {}
            elif msg.get("k") == "next":  # itérateur de l'enseignant parcouru par l'étudiant
                fn, a, kw = next, [gcbs[msg["f"]]], {}
            else:
                fn = gcbs[msg["f"]]
                a = [gdec(x) for x in msg["a"]]
                kw = {str(k): gdec(x) for k, x in msg["kw"].items()}
        except (_RunnerGone, _IsoFallback):
            raise
        except Exception:  # noqa: BLE001
            raise gone() from None
        try:
            rep = {"op": "cbret", "v": genc(fn(*a, **kw))}  # type: ignore[operator]
        except _IsoFallback:
            _ISO["fallback"] = True
            rep = {"op": "cbfail"}
        except _RunnerGone:
            raise
        except BaseException as e:  # noqa: BLE001
            rep = exc_reply(e)
        reply(rep)

    # ---------------------------------------------------------------- valeurs
    def g_other(v):
        if isinstance(v, _Obj):
            return {"$h": [own(v)["_tek_h"], None]}
        if isinstance(v, _ProxyMeta) and v.__dict__.get("_tek_h") is not None:
            return {"$h": [v.__dict__["_tek_h"], None]}
        if v is state["mod"]:
            return {"$h": [state["mh"], None]}
        if isinstance(v, type) and types_by_name.get(v.__name__) is v:
            return {"$ty": v.__name__}
        if callable(v) or isinstance(v, collections.abc.Iterator):
            s = gcb_ids.get(id(v))
            if s is None or s[1] is not v:
                s = (len(gcbs) + 1, v)
                gcbs[s[0]] = v
                gcb_ids[id(v)] = s
            return {"$cb" if callable(v) else "$it": s[0]}
        # Jamais de repli dans le même processus ici : la valeur peut dépendre de ce qu'a renvoyé l'étudiant.
        raise TypeError(f"Valeur non transmissible au code de l'étudiant : {type(v).__name__}.")

    def genc(v):
        return _enc(v, g_other)

    def g_dec_other(tag, x):
        if tag == "$h":
            if type(x) is not list or len(x) != 2 or type(x[0]) is not int:
                raise ValueError("handle")
            return obj_proxy(x[0], x[1])
        if tag == "$k":
            return cls_proxy(x)
        if tag == "$ty" and type(x) is str and x in types_by_name:
            return types_by_name[x]
        if tag == "$gcb" and type(x) is int:
            return gcbs[x]
        raise ValueError("balise inconnue")

    def gdec(v):
        return _dec(v, g_dec_other)

    def result(resp):
        if resp.get("k") == "ret":
            try:
                return gdec(resp.get("v"))
            except _DATA_ERRORS:
                raise gone() from None
        raise_remote(resp)

    def raise_remote(resp):
        kind = resp.get("k")
        if kind == "bad":
            raise StudentValueError("Valeur renvoyée refusée par la correction : valeur trop volumineuse ou illisible.")
        if kind != "exc":
            raise gone()
        exc = None
        args = None
        try:
            if "a" in resp:
                args = gdec(resp["a"])
                args = tuple(args) if type(args) is list else None
            if resp.get("h") is not None:
                exc = gdec({"$h": resp["h"]})
        except _DATA_ERRORS:
            raise gone() from None
        if not isinstance(exc, BaseException):
            cls = natives.get(resp.get("t"), RuntimeError)
            if cls is MemoryError:
                _MEM_HIT["flag"] = True
            try:
                exc = cls(*args) if args is not None else cls(str(resp.get("m", ""))[:MAX_MSG])
            except Exception:  # noqa: BLE001
                exc = RuntimeError(str(resp.get("m", ""))[:MAX_MSG])
        elif args is not None:
            BaseException.args.__set__(exc, args)  # type: ignore[attr-defined]
        line = resp.get("line")
        object.__getattribute__(exc, "__dict__")["_tek_line"] = line if type(line) is int else None
        raise exc

    # ---------------------------------------------------------------- requêtes
    def rop(h, o, *args):
        return result(ask({"op": "op", "h": h, "o": o, "a": [genc(a) for a in args]}))

    def rget(h, name):
        return result(ask({"op": "get", "h": h, "n": name}))

    def rset(h, name, value):
        result(ask({"op": "set", "h": h, "n": name, "v": genc(value)}))

    def rdel(h, name):
        result(ask({"op": "del", "h": h, "n": name}))

    def rcall(h, args, kwargs):
        resp = ask({"op": "call", "h": h, "a": [genc(a) for a in args],
                    "kw": {k: genc(a) for k, a in kwargs.items()}})
        if resp.get("k") != "ret":
            raise_remote(resp)
        try:
            for a, b in zip(args, resp.get("args") or []):
                if b is not None and type(a) in (list, dict, set):
                    nb = gdec(b)
                    if type(nb) is type(a):  # liste, dictionnaire ou ensemble modifié en place par l'étudiant
                        if type(a) is list:
                            a[:] = nb
                        else:
                            a.clear()
                            a.update(nb)
            return gdec(resp.get("v"))
        except _DATA_ERRORS:
            raise gone() from None

    def compare(self, op, other):
        """== et != : avec une valeur simple, mélangée à des témoins (audit R1). Entre deux objets de l'étudiant,
        le résultat est par définition celui de son __eq__."""
        h = own(self)["_tek_h"]
        try:
            _enc(other, _no_other)
        except _NotPlain:
            return rop(h, op, other)
        # Mêmes témoins pour une même valeur attendue : comparer plusieurs fois ne révèle pas laquelle est la vraie.
        key = (type(other), json.dumps(_enc(other, _no_other)))
        if key not in decoys:
            decoys[key] = _lookalikes(other, rng)
        vals = list(decoys[key])
        pos = rng.randint(0, len(vals))
        vals.insert(pos, other)
        resp = ask({"op": "cmp", "h": h, "o": op, "a": [_enc(v, _no_other) for v in vals]})
        if resp.get("k") != "cmpr":
            raise_remote(resp)
        items = resp.get("v")
        if type(items) is not list or len(items) != len(vals) or any(type(i) is not dict for i in items):
            raise gone()
        want = op == "ne"
        for i, it in enumerate(items):
            if i != pos and "r" in it and it["r"] is not want:
                raise StudentValueError(f"Valeur renvoyée refusée par la correction : un objet {type(self).__name__} "
                                        "se déclare égal à n'importe quelle valeur.")
        real = items[pos]
        if "x" in real:
            if type(real["x"]) is not dict:
                raise gone()
            raise_remote(real["x"])
        try:
            return gdec(real.get("r"))
        except _DATA_ERRORS:
            raise gone() from None

    # ---------------------------------------------------------------- mandataires
    class _ProxyMeta(type):
        """Classe de l'étudiant vue du correcteur : attributs de classe, instanciation, Enum… relayés."""

        def __new__(mcls, name, bases, ns, **kw):
            if "_tek_h" not in ns and any(isinstance(b, _ProxyMeta) for b in bases):
                raise fallback()  # l'enseignant dérive une classe de l'étudiant : correction dans le même processus
            return super().__new__(mcls, name, bases, ns, **kw)

        def __getattr__(cls, name):
            h = cls.__dict__.get("_tek_h")
            if h is None or name.startswith(("__", "_tek_")):
                raise AttributeError(name)
            return rget(h, name)

        def __setattr__(cls, name, value):
            h = cls.__dict__.get("_tek_h")
            if h is None or name.startswith(("__", "_tek_")):
                type.__setattr__(cls, name, value)
            else:
                rset(h, name, value)

        def __delattr__(cls, name):
            h = cls.__dict__.get("_tek_h")
            if h is None or name.startswith(("__", "_tek_")):
                type.__delattr__(cls, name)
            else:
                rdel(h, name)

        def __call__(cls, *args, **kwargs):
            h = cls.__dict__.get("_tek_h")
            if h is None:
                raise TypeError(f"{cls.__name__} : création impossible depuis les tests")
            return rcall(h, args, kwargs)

        def _h(cls):
            h = cls.__dict__.get("_tek_h")
            if h is None:
                raise TypeError(cls.__name__)
            return h

        def __iter__(cls):  # Enum
            return rop(cls._h(), "iter")

        def __len__(cls):
            return rop(cls._h(), "len")

        def __getitem__(cls, key):
            return rop(cls._h(), "getitem", key)

        def __contains__(cls, x):
            return rop(cls._h(), "contains", x)

    def _relay(o):
        def m(self, *a):
            return rop(own(self)["_tek_h"], o, *a)
        m.__name__ = f"__{o}__"
        return m

    def _getattr(self, name):
        if name.startswith(("__", "_tek_")):
            raise AttributeError(name)
        return rget(own(self)["_tek_h"], name)

    def _setattr(self, name, value):
        if name.startswith(("__", "_tek_")):
            object.__setattr__(self, name, value)
        else:
            rset(own(self)["_tek_h"], name, value)

    def _delattr(self, name):
        if name.startswith(("__", "_tek_")):
            object.__delattr__(self, name)
        else:
            rdel(own(self)["_tek_h"], name)

    def _exit(self, et=None, ev=None, tb=None):
        h = own(self)["_tek_h"]
        if et is None:
            return rop(h, "exit")
        t = genc(et) if isinstance(et, _ProxyMeta) or natives.get(getattr(et, "__name__", "")) is et \
            else {"$ty": "RuntimeError"}
        v = genc(ev) if isinstance(ev, _Obj) else str(ev)
        return result(ask({"op": "op", "h": h, "o": "exit", "a": [t, v]}))

    obj_ns: dict = {
        "_tek_h": None, "__module__": modname,
        "__eq__": lambda self, other: compare(self, "eq", other),
        "__ne__": lambda self, other: compare(self, "ne", other),
        "__call__": lambda self, *a, **kw: rcall(own(self)["_tek_h"], a, kw),
        "__getattr__": _getattr, "__setattr__": _setattr, "__delattr__": _delattr, "__exit__": _exit,
        "__deepcopy__": lambda self, memo=None: rop(own(self)["_tek_h"], "deepcopy"),
    }
    for o in ("lt", "le", "gt", "ge", "hash", "bool", "len", "iter", "next", "contains", "getitem", "setitem",
              "delitem", "str", "repr", "format", "int", "float", "complex", "bytes", "index", "abs", "neg", "pos",
              "invert", "round", "trunc", "floor", "ceil", "reversed", "enter", "copy", "divmod", "rdivmod"):
        obj_ns[f"__{o}__"] = _relay(o)
    for n in ("add", "sub", "mul", "matmul", "truediv", "floordiv", "mod", "pow", "lshift", "rshift", "and", "or",
              "xor"):
        for p in ("", "r", "i"):
            obj_ns[f"__{p}{n}__"] = _relay(p + n)
    _Obj = _ProxyMeta("_Obj", (), obj_ns)

    def native_cls(name):
        """Instance d'un type natif non transmissible (itérateur, map, exception native renvoyée…)."""
        name = name if type(name) is str else "object"
        c = ncls.get(name)
        if c is None:
            t = types_by_name.get(name)
            ns = {"_tek_h": None, "__module__": "builtins"}
            try:
                c = _ProxyMeta(name[:100], (_Obj, t) if t is not None and issubclass(t, BaseException) else (_Obj,), ns)
            except TypeError:
                c = _ProxyMeta(name[:100], (_Obj,), ns)
            ncls[name] = c
        return c

    def cls_proxy(ci, depth=0):
        """Classe de l'étudiant (avec ses bases : isinstance, issubclass et except fonctionnent)."""
        if type(ci) is not dict or depth > 20:
            raise ValueError("classe")
        if "x" in ci:
            t = types_by_name.get(ci["x"]) if type(ci["x"]) is str else None
            if t is None:
                raise ValueError("classe")
            return t
        h, name, bases = ci.get("i"), ci.get("n"), ci.get("b")
        if type(h) is not int or type(name) is not str or type(bases) is not list:
            raise ValueError("classe")
        c = pcls.get(h)
        if c is not None:
            return c
        proxies: list = []
        extra: list = []
        for b in bases[:8]:
            if type(b) is dict and "x" in b:
                t = types_by_name.get(b["x"]) if type(b["x"]) is str else None
                if t is not None and issubclass(t, BaseException) and t not in extra:
                    extra.append(t)  # exception de l'étudiant : le mandataire dérive aussi de l'exception native
            else:
                p = cls_proxy(b, depth + 1)
                if isinstance(p, _ProxyMeta) and p not in proxies:
                    proxies.append(p)
        ns = {"_tek_h": h, "__module__": modname, "__qualname__": name[:100]}
        try:
            c = _ProxyMeta(name[:100], tuple(proxies or [_Obj]) + tuple(extra), dict(ns))
        except TypeError:  # bases incompatibles : mandataire simple
            c = _ProxyMeta(name[:100], (_Obj,), dict(ns))
        pcls[h] = c
        return c

    def obj_proxy(h, ci):
        if h == state["mh"]:
            return state["mod"]
        p = pobj.get(h)
        if p is None:
            cls = native_cls(ci["x"]) if type(ci) is dict and "x" in ci else cls_proxy(ci)
            p = cls.__new__(cls)
            object.__getattribute__(p, "__dict__")["_tek_h"] = h
            pobj[h] = p
        return p

    class _Mod(types.ModuleType):
        """Module de l'étudiant vu des tests : from module import X, patch("module.f")… relayés."""

        def __getattr__(self, name):
            if name.startswith(("__", "_tek_")):
                raise AttributeError(name)
            return rget(state["mh"], name)

        def __setattr__(self, name, value):
            if name.startswith(("__", "_tek_")):
                types.ModuleType.__setattr__(self, name, value)
            else:
                rset(state["mh"], name, value)

        def __delattr__(self, name):
            if name.startswith(("__", "_tek_")):
                types.ModuleType.__delattr__(self, name)
            else:
                rdel(state["mh"], name)

    try:
        first = wait()
        if first.get("k") != "ready":
            if first.get("k") != "exc":
                raise gone()
            info = first.get("h")
            name = info[1].get("n") if type(info) is list and len(info) == 2 and type(info[1]) is dict else None
            name = name if type(name) is str else str(first.get("t", "Error"))
            msg = _short(f"{name}: {first.get('m', '')}")
            line = first.get("line")
            if type(line) is int:
                msg += f" (ligne {line} de ton fichier)"
            if name == "MemoryError":
                return {"status": "memory_limit", "message": "Mémoire dépassée.", "tests": []}
            return {"status": "runtime_error", "message": msg, "tests": []}
        if type(first.get("m")) is not int:
            raise gone()
        state["mh"] = first["m"]
        mod = _Mod(modname)
        mod.__file__ = student_path
        mod.__all__ = [n for n in first.get("all", []) if type(n) is str]  # type: ignore[attr-defined]
        state["mod"] = mod
        sys.modules[modname] = mod
        result_ = _run_tests(src, student_path)
        if _ISO["fallback"]:
            return None
        if _ISO["dead"]:
            raise _RunnerGone()
        if _MEM_HIT["flag"]:
            return {"status": "memory_limit", "message": "Mémoire dépassée.", "tests": []}
        return result_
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
    if sys.argv[1] == "--landlock-probe":
        _landlock_probe()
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
    # Verrou du système de fichiers exigé par sandbox.py s'il a été vérifié au démarrage (audit P4).
    if os.environ.get("TEK_LANDLOCK") == "1" and not _landlock_fs(workdir):
        os._exit(71)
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
        if iso is None:  # le test exige un accès direct au code de l'étudiant : correction dans ce processus
            _MEM_HIT["flag"] = False
            cap.parts.clear()
            cap.size, cap.truncated = 0, False
    if iso is not None:
        stdout = cap.getvalue()  # la sortie de l'exécutant y a été relayée au fil des requêtes
        iso["stdout"] = stdout[:8000]
        iso["stdout_truncated"] = _ISO["trunc"] or cap.truncated or len(stdout) > 8000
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
