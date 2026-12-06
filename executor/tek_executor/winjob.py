"""Isolation Windows par « Job Object » : limites imposées par le noyau Windows au processus de l'étudiant.

- mémoire maximale du processus (ProcessMemoryLimit)
- temps CPU maximal (PerProcessUserTimeLimit)
- un seul processus actif : impossible de lancer un sous-processus, même via ctypes
- tous les processus du job sont tués à la fermeture du job (KILL_ON_JOB_CLOSE)
- restrictions d'interface : presse-papiers, bureau, paramètres système, handles d'autres processus

Le processus est créé suspendu, rattaché au job, puis relancé : il n'exécute aucune instruction hors du job.
"""
import ctypes
import sys

AVAILABLE = sys.platform == "win32"

if sys.platform == "win32":
    from ctypes import wintypes
else:  # Linux (Render) : module inutilisé, mais importable sans dépendre de ctypes.wintypes
    class wintypes:
        DWORD = ctypes.c_uint32
        UINT = ctypes.c_uint
        HANDLE = ctypes.c_void_p
        LPCWSTR = ctypes.c_wchar_p

CREATE_SUSPENDED = 0x00000004
CREATE_NO_WINDOW = 0x08000000
ERROR_NOT_ENOUGH_QUOTA = 1816  # code de sortie quand le temps CPU du job est dépassé

_JOB_OBJECT_LIMIT_PROCESS_TIME = 0x00000002
_JOB_OBJECT_LIMIT_ACTIVE_PROCESS = 0x00000008
_JOB_OBJECT_LIMIT_PROCESS_MEMORY = 0x00000100
_JOB_OBJECT_LIMIT_DIE_ON_UNHANDLED_EXCEPTION = 0x00000400
_JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE = 0x00002000
_JobObjectBasicUIRestrictions = 4
_JobObjectExtendedLimitInformation = 9
_UI_ALL = 0x000000FF  # desktop, displaysettings, exitwindows, globalatoms, handles, read/write clipboard, systemparameters


class _IO_COUNTERS(ctypes.Structure):
    _fields_ = [(n, ctypes.c_ulonglong) for n in (
        "ReadOperationCount", "WriteOperationCount", "OtherOperationCount",
        "ReadTransferCount", "WriteTransferCount", "OtherTransferCount")]


class _BASIC_LIMIT(ctypes.Structure):
    _fields_ = [
        ("PerProcessUserTimeLimit", ctypes.c_longlong), ("PerJobUserTimeLimit", ctypes.c_longlong),
        ("LimitFlags", wintypes.DWORD), ("MinimumWorkingSetSize", ctypes.c_size_t),
        ("MaximumWorkingSetSize", ctypes.c_size_t), ("ActiveProcessLimit", wintypes.DWORD),
        ("Affinity", ctypes.c_size_t), ("PriorityClass", wintypes.DWORD), ("SchedulingClass", wintypes.DWORD),
    ]


class _EXTENDED_LIMIT(ctypes.Structure):
    _fields_ = [
        ("BasicLimitInformation", _BASIC_LIMIT), ("IoInfo", _IO_COUNTERS),
        ("ProcessMemoryLimit", ctypes.c_size_t), ("JobMemoryLimit", ctypes.c_size_t),
        ("PeakProcessMemoryUsed", ctypes.c_size_t), ("PeakJobMemoryUsed", ctypes.c_size_t),
    ]


class _UI_RESTRICTIONS(ctypes.Structure):
    _fields_ = [("UIRestrictionsClass", wintypes.DWORD)]


if sys.platform == "win32":
    _k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    _k32.CreateJobObjectW.restype = wintypes.HANDLE
    _k32.CreateJobObjectW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR]
    _k32.SetInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
    _k32.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
    _k32.TerminateJobObject.argtypes = [wintypes.HANDLE, wintypes.UINT]
    _k32.CloseHandle.argtypes = [wintypes.HANDLE]
    _ntdll = ctypes.WinDLL("ntdll")
    _ntdll.NtResumeProcess.argtypes = [wintypes.HANDLE]


def _check(ok) -> None:
    if not ok:
        raise ctypes.WinError(ctypes.get_last_error())


class Job:
    """Un job par exécution. Usage : job = Job(mem_mb, cpu_s); job.attach(popen); ...; job.close()."""

    def __init__(self, mem_mb: int, cpu_s: int):
        self.handle = _k32.CreateJobObjectW(None, None)
        _check(self.handle)
        try:
            info = _EXTENDED_LIMIT()
            b = info.BasicLimitInformation
            b.LimitFlags = (_JOB_OBJECT_LIMIT_PROCESS_TIME | _JOB_OBJECT_LIMIT_ACTIVE_PROCESS
                            | _JOB_OBJECT_LIMIT_PROCESS_MEMORY | _JOB_OBJECT_LIMIT_DIE_ON_UNHANDLED_EXCEPTION
                            | _JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE)
            b.PerProcessUserTimeLimit = int(cpu_s) * 10_000_000  # unités de 100 ns
            b.ActiveProcessLimit = 1
            info.ProcessMemoryLimit = int(mem_mb) * 1024 * 1024
            _check(_k32.SetInformationJobObject(self.handle, _JobObjectExtendedLimitInformation,
                                                ctypes.byref(info), ctypes.sizeof(info)))
            ui = _UI_RESTRICTIONS(_UI_ALL)
            _check(_k32.SetInformationJobObject(self.handle, _JobObjectBasicUIRestrictions,
                                                ctypes.byref(ui), ctypes.sizeof(ui)))
        except Exception:
            self.close()
            raise

    def attach(self, proc) -> None:
        """Rattache un processus créé avec CREATE_SUSPENDED, puis le relance."""
        handle = int(proc._handle)  # handle du processus fourni par subprocess
        _check(_k32.AssignProcessToJobObject(self.handle, handle))
        status = _ntdll.NtResumeProcess(handle)
        if status != 0:
            raise OSError(f"NtResumeProcess a échoué (0x{status & 0xFFFFFFFF:08X})")

    def kill(self) -> None:
        if self.handle:
            _k32.TerminateJobObject(self.handle, 1)

    def close(self) -> None:
        if self.handle:
            _k32.CloseHandle(self.handle)  # KILL_ON_JOB_CLOSE : tue tout ce qui reste
            self.handle = None
