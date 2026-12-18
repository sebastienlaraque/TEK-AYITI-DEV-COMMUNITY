from contexts.exercises.domain.grading import ExecutionResult, FileResult, score_message, student_view


def f(vis: str, passed: int, failed: int, weight: int = 1, status: str = "completed") -> FileResult:
    return FileResult(test_file_id="x", name=f"{vis}-file", visibility=vis, weight=weight, teacher_message="m", status=status,
                      passed=passed, failed=failed, errors=0,
                      tests=[{"name": "t", "outcome": "failed", "message": "attendu 42", "hint": {"code": "returned_none"}}])


def test_weighted_score_rounds_half_up() -> None:
    assert ExecutionResult("completed", "", [f("public", 1, 1, 1), f("hidden", 2, 0, 2)]).score() == 83
    assert ExecutionResult("completed", "", [f("public", 1, 1, 1)]).score() == 50
    assert ExecutionResult("completed", "", []).score() == 0


def test_failed_file_counts_zero() -> None:
    assert ExecutionResult("timeout", "", [f("public", 2, 0, status="timeout")]).score() == 0


def test_student_view_hides_hidden_test_details() -> None:
    view = student_view(ExecutionResult("completed", "", [f("public", 1, 1), f("hidden", 0, 3)]), 25)
    assert view["public"][0]["tests"][0]["message"] == "attendu 42"
    assert view["hidden"] == {"passed": 0, "total": 3}
    assert "42" not in str(view["hints"]) and "return" in view["hints"][0]
    assert "content" not in str(view)


def test_error_status_and_messages() -> None:
    view = student_view(ExecutionResult("compile_error", "SyntaxError ligne 2", []), 0)
    assert view["error"]["type"] == "compile_error" and "ligne 2" in view["error"]["detail"]
    assert score_message(100).startswith("Bravo") and score_message(70).startswith("Presque")


def test_snapshot_roundtrip() -> None:
    r = ExecutionResult("completed", "", [f("public", 1, 1)])
    assert ExecutionResult.from_snapshot(r.snapshot()).score() == r.score()


def _exception_hint(name: str) -> FileResult:
    return FileResult(test_file_id="x", name="cache", visibility="hidden", weight=1, teacher_message="", status="completed",
                      passed=0, failed=0, errors=1,
                      tests=[{"name": "t", "outcome": "error", "message": "", "hint": {"code": "exception", "type": name}}])


def test_hidden_hint_never_shows_a_student_made_exception_name() -> None:
    """Le nom d'une exception créée par l'étudiant (type("Fuite_41_1", …)) ferait sortir les valeurs du test caché."""
    view = student_view(ExecutionResult("completed", "", [_exception_hint("Fuite_41_1")]), 0)
    assert "41" not in str(view["hints"]) and "`Exception`" in view["hints"][0]


def test_hidden_hint_keeps_builtin_exception_names() -> None:
    view = student_view(ExecutionResult("completed", "", [_exception_hint("ZeroDivisionError")]), 0)
    assert "`ZeroDivisionError`" in view["hints"][0]
