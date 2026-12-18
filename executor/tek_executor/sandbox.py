"""Exécuteur local : lance le harnais dans un sous-processus cloisonné.

Niveaux d'isolation détectés au démarrage (voir detect_sandbox) :
  - "strong" : bubblewrap (réseau, PID, système de fichiers cloisonnés par l'OS)
  - "medium" : uid système dédié + rlimits (CPU, mémoire, fichiers, processus) + réseau bloqué côté Python
  - "weak"   : rlimits seulement (développement local, ou conteneur non-root)
"""
import ast
import os
import re
import secrets
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
from typing import TypedDict

from . import config
from . import winjob

if sys.platform != "win32":  # comptes système : POSIX uniquement
    import pwd

# Sous Windows, le python.exe d'un environnement virtuel est un lanceur qui crée le vrai interpréteur comme
# processus ENFANT : le Job Object (qui interdit les enfants) le ferait échouer. On lance donc l'interpréteur de base.
PYTHON = getattr(sys, "_base_executable", sys.executable) if sys.platform == "win32" else sys.executable

HARNESS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "harness.py")
FILENAME_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*\.py$")
_RESERVED = set(getattr(sys, "stdlib_module_names", ())) | {"pytest", "unittest", "teacher_tests", "harness"}

_sem = threading.BoundedSemaphore(config.MAX_CONCURRENT_RUNS)  # exécutions simultanées limitées
class SandboxState(TypedDict):
    level: str
    bwrap: bool
    uid: int | None
    gid: int | None
    winjob: bool
    guards: bool
    rlimits: bool
    netns: bool  # réseau coupé par un espace de noms Linux (unshare), sans bwrap
    seccomp: bool  # réseau coupé par un filtre seccomp installé par le harnais (sans privilège)
    landlock: bool  # écritures limitées au dossier de l'exécution par Landlock (noyau, sans privilège)


_state: SandboxState = {"level": "weak", "bwrap": False, "uid": None, "gid": None, "winjob": False, "guards": False,
                        "rlimits": False, "netns": False, "seccomp": False, "landlock": False}
# Espaces de noms Linux sans privilège : utilisateur (le code étudiant ne peut plus lire /proc/<pid>/environ des
# processus du serveur, qui contiennent les secrets), réseau (aucune interface hors loopback), processus (les autres
# processus sont invisibles) et montages (tout le système de fichiers repasse en lecture seule, sauf le dossier
# de l'exécution).
_UNSHARE = ["unshare", "--user", "--map-root-user", "--net", "--pid", "--fork", "--mount", "--mount-proc", "--"]
# Le dossier de l'exécution devient un tmpfs de WORKDIR_LIMIT_MB (audit R2 : sinon le code étudiant remplit le
# disque du serveur, RLIMIT_FSIZE ne bornant que la taille de CHAQUE fichier). Le répertoire courant garde une
# référence au dossier d'origine, recouvert par le tmpfs : on y recopie les fichiers de l'exécution.
_NS_PRELUDE = (
    'set -e; w="$1"; lim="$2"; shift 2; '
    'cd "$w"; mount -t tmpfs -o "size=${lim}m,mode=0700" tmpfs "$w"; cp -a . "$w"/; cd "$w"; '
    "awk '{print $2}' /proc/self/mounts | sort -u | while read -r m; do "
    'm=$(printf "%b" "$m"); mount -o remount,bind,ro "$m" 2>/dev/null || true; done; '
    'mount -o remount,bind,rw "$w"; '
    'exec "$@"'
)


def _ns_wrap(workdir: str, cmd: list[str]) -> list[str]:
    return [*_UNSHARE, "sh", "-c", _NS_PRELUDE, "tek-sandbox", workdir, str(config.WORKDIR_LIMIT_MB), *cmd]


_NS_PROBE = (
    "import os, socket, sys\n"
    "out = []\n"
    "try:\n    socket.create_connection(('1.1.1.1', 53), 2); out.append('NET')\n"
    "except OSError:\n    out.append('NONET')\n"
    "try:\n    open('/proc/%s/environ' % sys.argv[1], 'rb').read(); out.append('ENV')\n"
    "except OSError:\n    out.append('NOENV')\n"
    "try:\n    open(os.path.join(sys.argv[2], 'x'), 'w').write('x'); out.append('WRITE')\n"
    "except OSError:\n    out.append('NOWRITE')\n"
    "try:\n    open(os.path.join(sys.argv[3], 'x'), 'w').write('x'); out.append('INOK')\n"
    "except OSError:\n    out.append('INFAIL')\n"
    "try:\n    f = open(os.path.join(sys.argv[3], 'big'), 'wb')\n"
    "    for _ in range(int(sys.argv[4]) + 1):\n        f.write(bytes(1024 * 1024))\n"
    "    f.close(); out.append('DISKFULL')\n"
    "except OSError:\n    out.append('DISKCAP')\n"
    "print(' '.join(out))\n"
)


def _netns_available() -> bool:
    """Isolation par espaces de noms vérifiée : pas de réseau, pas d'accès à l'environnement du serveur,
    pas d'écriture hors du dossier de l'exécution, dossier limité à WORKDIR_LIMIT_MB. Linux uniquement (user namespaces non privilégiés)."""
    if sys.platform != "linux" or not (shutil.which("unshare") and shutil.which("mount")):
        return False
    os.makedirs(config.SANDBOX_BASE, exist_ok=True)
    work = tempfile.mkdtemp(prefix="run-probe-", dir=config.SANDBOX_BASE)
    outside = tempfile.mkdtemp(prefix="tek-probe-")
    try:
        r = subprocess.run(_ns_wrap(work, [PYTHON, "-I", "-c", _NS_PROBE, str(os.getpid()), outside, work,
                                                   str(config.WORKDIR_LIMIT_MB)]),
                           capture_output=True, text=True, timeout=15, env={"PATH": "/usr/local/bin:/usr/bin:/bin"})
        return r.returncode == 0 and r.stdout.split() == ["NONET", "NOENV", "NOWRITE", "INOK", "DISKCAP"]
    except (OSError, subprocess.SubprocessError):
        return False
    finally:
        shutil.rmtree(work, ignore_errors=True)
        shutil.rmtree(outside, ignore_errors=True)


def protect_own_memory() -> bool:
    """Rend le processus courant non « dumpable » : un processus du même utilisateur (le code étudiant quand
    il n'y a ni uid dédié ni espace de noms) ne peut plus lire /proc/<pid>/environ (les secrets) ni sa mémoire."""
    if sys.platform != "linux":
        return False
    try:
        import ctypes

        libc = ctypes.CDLL(None, use_errno=True)
        return libc.prctl(4, 0, 0, 0, 0) == 0  # PR_SET_DUMPABLE = 0
    except (OSError, AttributeError):
        return False


def _kernel_guard_available() -> bool:
    """Filtre seccomp du harnais vérifié : réseau IPv4/IPv6 refusé, AF_UNIX permis, environnement du serveur
    d'exécution illisible."""
    if sys.platform != "linux":
        return False
    try:
        r = subprocess.run([PYTHON, "-I", HARNESS, "--kernel-guard-probe", str(os.getpid())], check=False,
                           capture_output=True, text=True, timeout=15, env={"PATH": "/usr/local/bin:/usr/bin:/bin"},
                           user=_state["uid"], group=_state["gid"],
                           extra_groups=[] if _state["uid"] is not None else None)
        return r.returncode == 0 and r.stdout.split() == ["GUARD", "NONET", "NONET", "UNIX", "NOENV"]
    except (OSError, subprocess.SubprocessError):
        return False


def _landlock_available() -> bool:
    """Verrou Landlock du harnais vérifié : écriture permise dans le dossier de l'exécution, refusée ailleurs ;
    lecture des fichiers hors de Python et du dossier de l'exécution refusée."""
    if sys.platform != "linux":
        return False
    os.makedirs(config.SANDBOX_BASE, exist_ok=True)
    inside = tempfile.mkdtemp(prefix="run-probe-", dir=config.SANDBOX_BASE)
    outside = tempfile.mkdtemp(prefix="tek-probe-")
    try:
        with open(os.path.join(outside, "secret"), "w", encoding="utf-8") as f:
            f.write("x")
        _chown(inside)
        _chown(outside)
        _chown(os.path.join(outside, "secret"))
        r = subprocess.run([PYTHON, "-I", HARNESS, "--landlock-probe", inside, outside], check=False,
                           capture_output=True, text=True, timeout=15, env={"PATH": "/usr/local/bin:/usr/bin:/bin"},
                           user=_state["uid"], group=_state["gid"],
                           extra_groups=[] if _state["uid"] is not None else None)
        return r.returncode == 0 and r.stdout.split() == ["LANDLOCK", "INOK", "OUTDENIED", "READDENIED"]
    except (OSError, subprocess.SubprocessError):
        return False
    finally:
        shutil.rmtree(inside, ignore_errors=True)
        shutil.rmtree(outside, ignore_errors=True)


class ExecutorBusy(Exception):
    pass


def purge_stale_runs() -> int:
    """Au démarrage : supprime les dossiers d'exécution laissés par un arrêt brutal (aucune exécution en cours)."""
    removed = 0
    for base, prefix in ((config.SANDBOX_BASE, "run-"), (tempfile.gettempdir(), "tek-out-")):
        try:
            names = os.listdir(base)
        except OSError:
            continue
        for name in names:
            if name.startswith(prefix):
                shutil.rmtree(os.path.join(base, name), ignore_errors=True)
                removed += 1
    return removed


# ------------------------------------------------------------------ détection
def detect_sandbox() -> dict:
    protect_own_memory()  # l'auto-test seccomp vérifie que l'environnement de ce processus est illisible
    uid: int | None = None
    gid: int | None = None
    if sys.platform != "win32" and os.geteuid() == 0:
        try:
            pw = pwd.getpwuid(config.SANDBOX_UID)
            uid, gid = pw.pw_uid, pw.pw_gid
        except KeyError:
            uid, gid = config.SANDBOX_UID, config.SANDBOX_UID  # uid numérique sans entrée passwd
    _state["uid"], _state["gid"], _state["bwrap"] = uid, gid, False
    os.makedirs(config.SANDBOX_BASE, mode=0o711, exist_ok=True)
    purge_stale_runs()
    try:
        os.chmod(config.SANDBOX_BASE, 0o711)
    except OSError:
        pass
    level = "medium" if uid is not None else "weak"
    if winjob.AVAILABLE and _winjob_selftest():
        # Windows : limites imposées par le noyau (Job Object) + garde-fous Python vérifiés ci-dessous
        _state["winjob"] = True
    if shutil.which("bwrap"):
        _state["bwrap"], _state["level"] = True, "strong"
        if _selftest():
            level = "strong"
        else:
            _state["bwrap"] = False
    _state["level"] = level
    # vérifié : aucune connexion réseau possible depuis le code étudiant (recalculé à chaque détection)
    _state["netns"] = not _state["bwrap"] and _netns_available()
    # Toujours tenté (défense en profondeur) ; seule isolation réseau possible sans espaces de noms (Render natif).
    _state["seccomp"] = _kernel_guard_available()
    _state["landlock"] = _landlock_available()  # défense en profondeur (audit P4), seulement si le noyau le permet
    if not _selftest():
        raise RuntimeError("L'auto-test du bac à sable a échoué : l'exécution du code étudiant est impossible.")
    _state["guards"] = _guards_selftest()
    if _state["winjob"] and _state["guards"] and level == "weak":
        _state["level"] = "medium"
    elif not winjob.AVAILABLE and _state["guards"] and level == "weak" and _rlimit_selftest():
        # Linux sans root (Vercel, conteneur non privilégié) : limites du noyau + garde-fous Python vérifiés
        _state["rlimits"], _state["level"] = True, "medium"
    if config.STRICT_SANDBOX and not (_state["bwrap"] or _state["netns"] or _state["seccomp"]):
        raise RuntimeError("STRICT_SANDBOX=1 : isolation insuffisante sur cette machine (ni bwrap, ni espaces de "
                           "noms unshare, ni filtre seccomp vérifiés).")
    return dict(_state)


def _rlimit_selftest() -> bool:
    """Vérifie que le noyau applique bien la limite de mémoire au code étudiant (setrlimit)."""
    try:
        res = execute_local({
            "language": "python", "student_filename": "memprobe.py",
            "student_code": "def grab():\n    return len(bytearray(400 * 1024 * 1024))\n",
            "test_files": [{"id": "m", "content": "from memprobe import grab\nassert grab() > 0\n",
                            "weight": 1, "visibility": "public"}],
            "limits": {"memory_mb": 128, "time_seconds": 5},
        }, _check=True)
        return res["status"] == "memory_limit"
    except Exception:
        return False


def _winjob_selftest() -> bool:
    """Vérifie que Windows applique bien les limites : sous-processus refusé et mémoire bornée."""
    probe = (
        "import subprocess, sys\n"
        "try:\n    subprocess.run([sys.executable, '-c', '0'], timeout=5); print('SPAWN_OK')\n"
        "except OSError:\n    print('SPAWN_BLOCKED')\n"
        "try:\n    b = bytearray(400 * 1024 * 1024); print('MEM_OK')\n"
        "except MemoryError:\n    print('MEM_BLOCKED')\n"
    )
    job = None
    try:
        job = winjob.Job(mem_mb=128, cpu_s=5)
        env = {"SYSTEMROOT": os.environ.get("SYSTEMROOT", r"C:\Windows"), "PATH": os.environ.get("PATH", "")}
        proc = subprocess.Popen([PYTHON, "-I", "-c", probe], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                stdin=subprocess.DEVNULL, env=env,
                                creationflags=winjob.CREATE_SUSPENDED | winjob.CREATE_NO_WINDOW)
        try:
            job.attach(proc)
        except Exception:
            proc.kill()
            raise
        out = proc.communicate(timeout=15)[0].decode(errors="replace")
        return "SPAWN_BLOCKED" in out and "MEM_BLOCKED" in out
    except Exception:
        return False
    finally:
        if job:
            job.close()


def _guards_selftest() -> bool:
    """Vérifie que le code étudiant ne peut ni lire un fichier du serveur, ni ouvrir le réseau, ni utiliser ctypes,
    ni lancer de commande. Le niveau « moyen » sous Windows n'est accordé que si tout est bien bloqué."""
    code = (
        "import os\n"
        "def probe():\n"
        "    out = []\n"
        f"    for name, act in [('file', lambda: open({HARNESS!r}).read()),\n"
        "                      ('net', lambda: __import__('socket').socket()),\n"
        "                      ('ctypes', lambda: __import__('ctypes').CDLL('kernel32' if os.name == 'nt' else None)),\n"
        "                      ('proc', lambda: os.system('echo x'))]:\n"
        "        try:\n            act(); out.append(name)\n"
        "        except Exception:\n            pass\n"
        "    return out\n"
    )
    try:
        res = execute_local({
            "language": "python", "student_filename": "guardprobe.py", "student_code": code,
            "test_files": [{"id": "g", "content": "from guardprobe import probe\nassert probe() == []\n",
                            "weight": 1, "visibility": "public"}],
            "limits": {},
        }, _check=True)
        return res["status"] == "completed" and res["results"][0]["passed"] == 1
    except Exception:
        return False


def _selftest() -> bool:
    try:
        res = execute_local(
            {
                "language": "python",
                "student_filename": "selftest.py",
                "student_code": "def double(x):\n    return x * 2\n",
                "test_files": [
                    {"id": "t", "content": "from selftest import double\nassert double(2) == 4\n", "weight": 1, "visibility": "public"}
                ],
                "limits": {},
            },
            _check=True,
        )
        return res["status"] == "completed" and res["results"][0]["passed"] == 1
    except Exception:
        return False


def sandbox_info() -> dict:
    return {"level": _state["level"], "bwrap": _state["bwrap"], "uid_drop": _state["uid"] is not None,
            "windows_job": _state["winjob"], "python_guards": _state["guards"], "rlimits": _state["rlimits"],
            "seccomp": _state["seccomp"], "landlock": _state["landlock"], "network_isolated": _state["bwrap"] or _state["netns"] or _state["seccomp"]}


# ------------------------------------------------------------------ exécution
def _empty_file_result(tf, status, message="", detail_tests=None):
    return {
        "test_file_id": tf["id"], "status": status, "passed": 0, "failed": 0, "errors": 0,
        "messages": [message] if message else [], "tests": detail_tests or [], "duration_ms": 0,
        "stdout": "", "stdout_truncated": False, "detail": message,
    }


def _chown(path: str) -> None:
    uid, gid = _state["uid"], _state["gid"]
    if sys.platform != "win32" and uid is not None and gid is not None:
        os.chown(path, uid, gid)


def _build_cmd(workdir: str, modname: str, tfile: str, mem: int, cpu: int, out_limit: int) -> list[str]:
    base = [PYTHON, "-I", HARNESS, workdir, modname, tfile, str(mem), str(cpu), str(out_limit)]
    if _state["bwrap"]:
        return [
            "bwrap", "--unshare-all", "--die-with-parent", "--new-session",
            "--ro-bind", "/", "/", "--bind", workdir, workdir,
            "--dev", "/dev", "--proc", "/proc", "--chdir", workdir,
            *(["--uid", str(_state["uid"]), "--gid", str(_state["gid"])] if _state["uid"] is not None else []),
            *base,
        ]
    if _state["netns"]:
        return _ns_wrap(workdir, base)  # espaces de noms (limites mémoire/CPU appliquées par le harnais)
    return base


def _run_harness(workdir, modname, tf, time_s, mem, out_limit) -> dict:
    nonce = secrets.token_hex(16)
    tfile = os.path.join(workdir, f".t{secrets.token_hex(6)}")
    with open(tfile, "w", encoding="utf-8") as f:
        f.write(nonce + "\n" + tf["content"])
    os.chmod(tfile, 0o600)
    _chown(tfile)
    outdir = tempfile.mkdtemp(prefix="tek-out-")  # lisible seulement par le processus parent
    out_path = os.path.join(outdir, "out")
    # TMPDIR = dossier de l'exécution : tout fichier temporaire du code étudiant est supprimé avec lui.
    env = {"PATH": "/usr/local/bin:/usr/bin:/bin", "PYTHONDONTWRITEBYTECODE": "1", "LANG": "C.UTF-8", "HOME": workdir,
           "TMPDIR": workdir, "TEMP": workdir, "TMP": workdir}
    if _state["seccomp"]:
        env["TEK_KERNEL_GUARD"] = "1"  # le harnais refuse de lancer le code étudiant sans son filtre
    if _state["landlock"]:
        env["TEK_LANDLOCK"] = "1"  # idem pour le verrou du système de fichiers
    if os.name == "nt":  # Python a besoin de SYSTEMROOT pour démarrer sous Windows
        env.update(PATH=os.environ.get("PATH", ""), SYSTEMROOT=os.environ.get("SYSTEMROOT", r"C:\Windows"),
                   PYTHONIOENCODING="utf-8")
    job = None
    creationflags = 0
    user: int | None = None
    group: int | None = None
    extra_groups: list[int] | None = None
    if _state["winjob"]:
        job = winjob.Job(mem, max(1, int(time_s + 0.999)) + 1)
        creationflags = winjob.CREATE_SUSPENDED | winjob.CREATE_NO_WINDOW
    if _state["uid"] is not None and not _state["bwrap"]:
        user, group, extra_groups = _state["uid"], _state["gid"], []
    t0 = time.monotonic()
    timed_out = False
    try:
        with open(out_path, "wb") as fo:
            proc = subprocess.Popen(
                _build_cmd(workdir, modname, tfile, mem, max(1, int(time_s + 0.999)), out_limit),
                cwd=workdir, env=env, stdin=subprocess.DEVNULL, stdout=fo, stderr=fo,
                close_fds=True, start_new_session=True, creationflags=creationflags,
                user=user, group=group, extra_groups=extra_groups,
            )
            if job:
                try:
                    job.attach(proc)  # processus créé suspendu : relancé seulement une fois dans le job
                except Exception:
                    proc.kill()
                    proc.wait()
                    raise
            try:
                proc.wait(timeout=time_s + 0.5)
            except subprocess.TimeoutExpired:
                timed_out = True
            finally:
                try:
                    if job:
                        job.close()  # KILL_ON_JOB_CLOSE : tue le processus et tout ce qui resterait
                        job = None
                    elif sys.platform != "win32":
                        os.killpg(proc.pid, signal.SIGKILL)  # tue aussi les éventuels processus restants
                    elif proc.poll() is None:
                        proc.kill()
                except (ProcessLookupError, PermissionError, OSError):
                    pass
                proc.wait()
        elapsed = time.monotonic() - t0
        with open(out_path, "rb") as fi:
            data = fi.read(1_000_000).decode("utf-8", "replace")
    finally:
        if job:
            job.close()
        shutil.rmtree(outdir, ignore_errors=True)
        try:
            os.remove(tfile)
        except OSError:
            pass
    parsed = None
    for line in reversed(data.splitlines()):
        if line.startswith(nonce):
            try:
                import json
                parsed = json.loads(line[len(nonce):])
            except ValueError:
                parsed = None
            break
    duration = int(elapsed * 1000)
    if timed_out:
        return {"status": "timeout", "tests": [], "message": "Temps limite dépassé : boucle infinie ?", "duration_ms": duration}
    if parsed is None:
        rc = proc.returncode
        sigkill = -getattr(signal, "SIGKILL", 9)
        sigxcpu = -getattr(signal, "SIGXCPU", 24)
        sigxfsz = -getattr(signal, "SIGXFSZ", 25)
        if rc in (sigxcpu, sigkill, winjob.ERROR_NOT_ENOUGH_QUOTA) and elapsed >= time_s * 0.8:
            return {"status": "timeout", "tests": [], "message": "Temps limite dépassé : boucle infinie ?", "duration_ms": duration}
        if rc == sigkill:
            return {"status": "memory_limit", "tests": [], "message": "Mémoire dépassée.", "duration_ms": duration}
        if rc == sigxfsz:
            return {"status": "runtime_error", "tests": [], "message": "Sortie ou fichier trop volumineux.", "duration_ms": duration}
        return {"status": "runtime_error", "tests": [], "message": "Le programme s'est arrêté de façon inattendue.", "duration_ms": duration}
    parsed["duration_ms"] = duration
    return parsed


def execute_local(payload: dict, _check: bool = False) -> dict:
    lim = payload.get("limits") or {}
    time_s = min(float(lim.get("time_seconds", config.TIME_LIMIT_SECONDS)), 10.0)
    mem = min(int(lim.get("memory_mb", config.MEMORY_LIMIT_MB)), 1024)
    out_limit = min(int(lim.get("max_output_bytes", config.MAX_OUTPUT_BYTES)), 262144)
    filename = payload.get("student_filename", "")
    code = payload.get("student_code", "")
    tests = payload.get("test_files", [])
    if not FILENAME_RE.match(filename) or (filename[:-3] in _RESERVED and not _check):
        raise ValueError("Nom de fichier étudiant invalide.")
    if len(code) > 200_000 or len(tests) > 50:
        raise ValueError("Requête trop volumineuse.")
    modname = filename[:-3]

    # Erreur de compilation : inutile de lancer un processus
    try:
        ast.parse(code)
    except SyntaxError as e:
        msg = f"SyntaxError: {e.msg} (ligne {e.lineno})"
        return {
            "status": "compile_error",
            "results": [_empty_file_result(tf, "compile_error", msg) for tf in tests],
            "stdout_truncated": False,
        }
    except (RecursionError, MemoryError, ValueError):
        return {
            "status": "compile_error",
            "results": [_empty_file_result(tf, "compile_error", "Code illisible.") for tf in tests],
            "stdout_truncated": False,
        }

    if not _sem.acquire(timeout=20):
        raise ExecutorBusy("Serveur d'exécution occupé.")
    workdir = tempfile.mkdtemp(prefix="run-", dir=config.SANDBOX_BASE)
    try:
        os.chmod(workdir, 0o700)
        _chown(workdir)
        spath = os.path.join(workdir, filename)
        with open(spath, "w", encoding="utf-8") as f:
            f.write(code + "\n")
        os.chmod(spath, 0o644)
        _chown(spath)
        os.chmod(workdir, 0o755 if _state["bwrap"] else 0o700)

        results, any_trunc = [], False
        for tf in tests:
            r = _run_harness(workdir, modname, tf, time_s, mem, out_limit)
            rows = r.get("tests", [])
            passed = sum(1 for t in rows if t["outcome"] == "passed")
            failed = sum(1 for t in rows if t["outcome"] == "failed")
            errors = sum(1 for t in rows if t["outcome"] == "error")
            msgs = [t["message"] for t in rows if t["outcome"] != "passed" and t["message"]]
            if r.get("message") and r["status"] != "completed":
                msgs.insert(0, r["message"])
            trunc = bool(r.get("stdout_truncated"))
            any_trunc = any_trunc or trunc
            results.append({
                "test_file_id": tf["id"], "status": r["status"], "passed": passed, "failed": failed, "errors": errors,
                "messages": msgs, "tests": rows, "duration_ms": r.get("duration_ms", 0),
                "stdout": r.get("stdout", ""), "stdout_truncated": trunc, "detail": r.get("message", ""),
            })
        statuses = [r["status"] for r in results]
        overall = "completed"
        for s in ("compile_error", "timeout", "memory_limit", "runtime_error"):
            if s in statuses:
                overall = s
                break
        return {"status": overall, "results": results, "stdout_truncated": any_trunc}
    finally:
        shutil.rmtree(workdir, ignore_errors=True)
        _sem.release()
