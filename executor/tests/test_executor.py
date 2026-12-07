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
    assert cmd[:5] == ["unshare", "--user", "--map-root-user", "--net", "--"]
    monkeypatch.setitem(sandbox._state, "netns", False)
    assert sandbox._build_cmd("/tmp/w", "m", "/tmp/w/t", 256, 5, 1000)[0] == sandbox.PYTHON
    assert sandbox.sandbox_info()["network_isolated"] is False


def test_netns_probe_is_skipped_off_linux() -> None:
    import sys

    from tek_executor import sandbox
    if sys.platform != "linux":
        assert sandbox._netns_available() is False
