"""Client du service d'exécution séparé (executor/). Django n'exécute jamais de code étudiant."""

import json
import logging
import urllib.error
import urllib.request
from typing import Any

from django.conf import settings

from ..domain.grading import ExecutionResult, FileResult
from ..domain.model import TestFile
from ..domain.ports import ExecutorUnavailable

log = logging.getLogger("tek.exercises.executor")

def _limits() -> dict[str, int]:
    return {"time_seconds": 5, "memory_mb": settings.EXECUTION_MEMORY_MB, "max_output_bytes": 65536}


class HttpCodeExecutor:
    def __init__(self, url: str | None = None, api_key: str | None = None) -> None:
        self.url = (url or settings.EXECUTOR_URL).rstrip("/")
        self.api_key = api_key or settings.EXECUTOR_API_KEY

    def run(self, student_filename: str, code: str, tests: list[TestFile]) -> ExecutionResult:
        payload = {
            "language": "python", "student_filename": student_filename, "student_code": code, "limits": _limits(),
            "test_files": [{"id": str(t.id), "content": t.content, "weight": t.weight, "visibility": t.visibility.value}
                           for t in tests],
        }
        req = urllib.request.Request(  # noqa: S310 - URL interne fixée par la configuration
            f"{self.url}/execute", data=json.dumps(payload).encode(), method="POST",
            headers={"Content-Type": "application/json", "Authorization": f"Bearer {self.api_key}"},
        )
        try:
            with urllib.request.urlopen(req, timeout=30 + 6 * max(1, len(tests))) as resp:  # noqa: S310
                raw: dict[str, Any] = json.loads(resp.read())
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError) as exc:
            log.warning("Service d'exécution indisponible : %s", type(exc).__name__)
            raise ExecutorUnavailable("Le service d'exécution est indisponible.") from exc
        return to_result(raw, tests)


def to_result(raw: dict[str, Any], tests: list[TestFile]) -> ExecutionResult:
    if raw.get("status") == "infrastructure_error":
        return ExecutionResult(status="infrastructure_error", detail=str(raw.get("error", "")), files=[])
    by_id = {str(t.id): t for t in tests}
    files: list[FileResult] = []
    for r in raw.get("results", []):
        t = by_id.get(str(r.get("test_file_id")))
        if t is None:
            continue
        files.append(FileResult(
            test_file_id=str(t.id), name=t.name, visibility=t.visibility.value, weight=t.weight,
            teacher_message=t.teacher_message, status=str(r.get("status", "completed")), passed=int(r.get("passed", 0)),
            failed=int(r.get("failed", 0)), errors=int(r.get("errors", 0)), tests=list(r.get("tests", [])),
            detail=str(r.get("detail", "")), stdout=str(r.get("stdout", "")),
        ))
    detail = next((f.detail for f in files if f.status != "completed" and f.detail), "")
    return ExecutionResult(status=str(raw.get("status", "completed")), detail=detail, files=files)
