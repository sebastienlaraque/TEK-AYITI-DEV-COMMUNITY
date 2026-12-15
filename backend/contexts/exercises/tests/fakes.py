from dataclasses import replace
from uuid import UUID

from contexts.exercises.domain.grading import ExecutionResult, FileResult
from contexts.exercises.domain.model import Exercise, Submission, TestFile, Workspace
from contexts.exercises.domain.ports import ExecutorUnavailable


class Mem:
    def __init__(self) -> None:
        self.exercises: dict[UUID, Exercise] = {}
        self.tests: dict[UUID, TestFile] = {}
        self.workspaces: dict[tuple[UUID, UUID], Workspace] = {}
        self.subs: dict[UUID, Submission] = {}


class Exercises:
    def __init__(self, m: Mem) -> None:
        self.m = m

    def get(self, i):  # type: ignore[no-untyped-def]
        e = self.m.exercises.get(i)
        return replace(e) if e else None

    def add(self, e):  # type: ignore[no-untyped-def]
        self.m.exercises[e.id] = replace(e)

    def save(self, e, expected_version):  # type: ignore[no-untyped-def]
        if self.m.exercises[e.id].version != expected_version:
            return False
        self.m.exercises[e.id] = replace(e)
        return True

    def delete(self, i):  # type: ignore[no-untyped-def]
        self.m.exercises.pop(i, None)

    def list(self, *, statuses, author_id, search):  # type: ignore[no-untyped-def]
        return [e for e in self.m.exercises.values() if (not statuses or e.status.value in statuses)
                and (not author_id or e.author_id == author_id)]


class TestFiles:
    __test__ = False

    def __init__(self, m: Mem) -> None:
        self.m = m

    def get(self, i):  # type: ignore[no-untyped-def]
        return self.m.tests.get(i)

    def for_exercise(self, ex_id, visibility=None):  # type: ignore[no-untyped-def]
        return [t for t in self.m.tests.values()
                if t.exercise_id == ex_id and (not visibility or t.visibility.value == visibility)]

    def count(self, ex_id):  # type: ignore[no-untyped-def]
        return len(self.for_exercise(ex_id))

    def add(self, t):  # type: ignore[no-untyped-def]
        self.m.tests[t.id] = t

    save = add

    def delete(self, i):  # type: ignore[no-untyped-def]
        self.m.tests.pop(i, None)


class Workspaces:
    def __init__(self, m: Mem) -> None:
        self.m = m

    def get(self, s, e):  # type: ignore[no-untyped-def]
        w = self.m.workspaces.get((s, e))
        return replace(w) if w else None

    def get_for_update(self, s, e, starter):  # type: ignore[no-untyped-def]
        self.m.workspaces.setdefault((s, e), Workspace(student_id=s, exercise_id=e, code=starter))
        return replace(self.m.workspaces[(s, e)])

    def save(self, w):  # type: ignore[no-untyped-def]
        self.m.workspaces[(w.student_id, w.exercise_id)] = replace(w)

    def for_exercise(self, e):  # type: ignore[no-untyped-def]
        return [w for (_, ex), w in self.m.workspaces.items() if ex == e]

    def replace_code_if(self, s, e, expected, new):  # type: ignore[no-untyped-def]
        w = self.m.workspaces.get((s, e))
        if w is None or w.locked or w.code != expected:
            return False
        w.code = new
        return True


class Subs:
    def __init__(self, m: Mem) -> None:
        self.m = m

    def get(self, i):  # type: ignore[no-untyped-def]
        return self.m.subs.get(i)

    def add(self, s):  # type: ignore[no-untyped-def]
        self.m.subs[s.id] = s

    def delete(self, i):  # type: ignore[no-untyped-def]
        self.m.subs.pop(i, None)

    def count(self, st, ex):  # type: ignore[no-untyped-def]
        return len(self.for_student(st, ex))

    def for_student(self, st, ex=None):  # type: ignore[no-untyped-def]
        return [s for s in self.m.subs.values() if s.student_id == st and (ex is None or s.exercise_id == ex)]

    def for_exercise(self, ex):  # type: ignore[no-untyped-def]
        return [s for s in self.m.subs.values() if s.exercise_id == ex]

    def best_scores(self, st):  # type: ignore[no-untyped-def]
        out: dict[UUID, tuple[int, int]] = {}
        for s in self.for_student(st):
            best, n = out.get(s.exercise_id, (0, 0))
            out[s.exercise_id] = (max(best, s.score), n + 1)
        return out


class FakeExecutor:
    """Réussit tous les tests si le code contient « OK », sinon la moitié échoue ; panne si down=True."""

    def __init__(self) -> None:
        self.down = False
        self.calls: list[str] = []

    def run(self, filename: str, code: str, tests: list[TestFile]) -> ExecutionResult:
        self.calls.append(code)
        if self.down:
            raise ExecutorUnavailable()
        ok = "OK" in code
        files = [FileResult(test_file_id=str(t.id), name=t.name, visibility=t.visibility.value, weight=t.weight,
                            teacher_message=t.teacher_message, status="completed", passed=2 if ok else 1,
                            failed=0 if ok else 1, errors=0,
                            tests=[{"name": "test_a", "outcome": "passed", "message": ""},
                                   {"name": "test_b", "outcome": "passed" if ok else "failed",
                                    "message": "secret 42" if t.visibility.value == "hidden" else "attendu 3",
                                    "hint": None if ok else {"code": "assertion"}}])
                 for t in tests]
        return ExecutionResult(status="completed", detail="", files=files)
