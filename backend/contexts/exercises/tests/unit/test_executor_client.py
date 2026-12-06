import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import Any
from uuid import uuid4

import pytest

from contexts.exercises.domain.model import TestFile, Visibility
from contexts.exercises.domain.ports import ExecutorUnavailable
from contexts.exercises.infrastructure.executor_client import HttpCodeExecutor

EX = uuid4()
PUB = TestFile(id=uuid4(), exercise_id=EX, name="Base", content="t", teacher_message="Relisez")
HID = TestFile(id=uuid4(), exercise_id=EX, name="Cachés", content="t", visibility=Visibility.HIDDEN, weight=2)


def serve(reply: dict[str, Any], status: int = 200) -> tuple[HTTPServer, list[dict[str, Any]]]:
    seen: list[dict[str, Any]] = []

    class H(BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            seen.append({"auth": self.headers["Authorization"],
                         "body": json.loads(self.rfile.read(int(self.headers["Content-Length"])))})
            data = json.dumps(reply).encode()
            self.send_response(status)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *args: Any) -> None:
            pass

    srv = HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, seen


def test_maps_results_and_sends_key() -> None:
    srv, seen = serve({"status": "completed", "results": [
        {"test_file_id": str(PUB.id), "status": "completed", "passed": 1, "failed": 0, "errors": 0, "tests": []},
        {"test_file_id": str(HID.id), "status": "runtime_error", "passed": 0, "failed": 0, "errors": 1, "detail": "boom"},
        {"test_file_id": "inconnu", "status": "completed", "passed": 9, "failed": 0, "errors": 0},
    ]})
    try:
        r = HttpCodeExecutor(f"http://127.0.0.1:{srv.server_port}", "cle").run("calc.py", "code", [PUB, HID])
    finally:
        srv.shutdown()
    assert seen[0]["auth"] == "Bearer cle" and seen[0]["body"]["student_filename"] == "calc.py"
    assert [f.name for f in r.files] == ["Base", "Cachés"] and r.detail == "boom"
    assert r.files[0].teacher_message == "Relisez" and r.score() == 33


def test_infrastructure_error_passthrough() -> None:
    srv, _ = serve({"status": "infrastructure_error", "error": "busy"})
    try:
        r = HttpCodeExecutor(f"http://127.0.0.1:{srv.server_port}", "cle").run("calc.py", "x", [PUB])
    finally:
        srv.shutdown()
    assert r.status == "infrastructure_error" and r.files == []


@pytest.mark.parametrize("status", [401, 503])
def test_http_errors_mean_unavailable(status: int) -> None:
    srv, _ = serve({"error": "x"}, status)
    try:
        with pytest.raises(ExecutorUnavailable):
            HttpCodeExecutor(f"http://127.0.0.1:{srv.server_port}", "cle").run("calc.py", "x", [PUB])
    finally:
        srv.shutdown()


def test_connection_refused_means_unavailable() -> None:
    with pytest.raises(ExecutorUnavailable):
        HttpCodeExecutor("http://127.0.0.1:1", "cle").run("calc.py", "x", [PUB])
