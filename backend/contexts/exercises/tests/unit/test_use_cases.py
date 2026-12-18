from uuid import uuid4

import pytest

from contexts.exercises.application import use_cases as uc
from contexts.exercises.domain.model import (
    Actor,
    AttemptsExhausted,
    NoTests,
    StaleVersion,
    SubmissionsClosed,
    WorkspaceLocked,
)
from contexts.exercises.tests.fakes import Exercises, FakeExecutor, Mem, Subs, TestFiles, Workspaces
from shared.application.testing import FakeClock, FakeUnitOfWork
from shared.domain.errors import NotFound, PermissionDenied, ValidationError

MENTOR = Actor(uuid4(), "mentor")
OTHER_MENTOR = Actor(uuid4(), "mentor")
ADMIN = Actor(uuid4(), "admin")
STUDENT = Actor(uuid4(), "student")


@pytest.fixture
def env():  # type: ignore[no-untyped-def]
    m, ex = Mem(), FakeExecutor()
    repos = uc.Repos(Exercises(m), TestFiles(m), Workspaces(m), Subs(m))
    clock = FakeClock()
    return {
        "m": m, "executor": ex, "clock": clock, "repos": repos,
        "manage": uc.ManageExercises(repos, FakeUnitOfWork(), ex),
        "student": uc.StudentExercises(repos, FakeUnitOfWork(), clock, ex),
        "subs": uc.Submissions(repos, FakeUnitOfWork()),
    }


def published(env, **kw):  # type: ignore[no-untyped-def]
    ex = env["manage"].create(MENTOR, {"title": "Calculer un total", "student_filename": "calc.py",
                                       "starter_code": "def total():\n    pass\n", "solution_code": "SECRET", **kw})
    env["manage"].add_test(MENTOR, ex.id, {"name": "Base", "content": "assert 1", "visibility": "public"})
    env["manage"].add_test(MENTOR, ex.id, {"name": "Cachés", "content": "HIDDEN TEST", "visibility": "hidden", "weight": 2})
    return env["manage"].change_status(MENTOR, ex.id, "published")


class TestManagement:
    def test_students_cannot_manage(self, env) -> None:  # type: ignore[no-untyped-def]
        with pytest.raises(PermissionDenied):
            env["manage"].create(STUDENT, {"title": "Titre ok", "student_filename": "a.py"})

    def test_only_author_or_admin_can_edit(self, env) -> None:  # type: ignore[no-untyped-def]
        ex = published(env)
        with pytest.raises(PermissionDenied):
            env["manage"].update(OTHER_MENTOR, ex.id, ex.version, {"title": "Volé"})
        assert env["manage"].update(ADMIN, ex.id, ex.version, {"title": "Par admin"}).title == "Par admin"

    def test_partial_update_keeps_other_fields(self, env) -> None:  # type: ignore[no-untyped-def]
        ex = published(env)
        out = env["manage"].update(MENTOR, ex.id, ex.version, {"title": "Nouveau titre"})
        assert out.solution_code == "SECRET" and out.starter_code.startswith("def total")

    def test_new_starter_code_reaches_students_who_have_not_written_anything(self, env) -> None:  # type: ignore[no-untyped-def]
        ex = published(env)
        ws = env["repos"].workspaces
        untouched = ws.get_for_update(uuid4(), ex.id, ex.starter_code)
        spaced = ws.get_for_update(uuid4(), ex.id, ex.starter_code)
        ws.replace_code_if(spaced.student_id, ex.id, spaced.code, ex.starter_code.replace("\n", "\r\n") + "\n\n")
        written = ws.get_for_update(uuid4(), ex.id, ex.starter_code)
        ws.replace_code_if(written.student_id, ex.id, written.code, "def total():\n    return 42\n")
        locked = ws.get_for_update(uuid4(), ex.id, ex.starter_code)
        locked.locked = True
        ws.save(locked)

        new = "def total(a, b):\n    pass\n"
        env["manage"].update(MENTOR, ex.id, ex.version, {"starter_code": new})

        code = {w.student_id: w.code for w in ws.for_exercise(ex.id)}
        assert code[untouched.student_id] == new and code[spaced.student_id] == new
        assert code[written.student_id] == "def total():\n    return 42\n"  # travail de l'étudiant conservé
        assert code[locked.student_id] == ex.starter_code  # solution soumise : jamais modifiée

    def test_other_edits_leave_workspaces_alone(self, env) -> None:  # type: ignore[no-untyped-def]
        ex = published(env)
        w = env["repos"].workspaces.get_for_update(uuid4(), ex.id, ex.starter_code)
        env["manage"].update(MENTOR, ex.id, ex.version, {"title": "Autre titre", "starter_code": ex.starter_code + "\n"})
        assert env["repos"].workspaces.get(w.student_id, ex.id).code == ex.starter_code

    def test_optimistic_lock(self, env) -> None:  # type: ignore[no-untyped-def]
        ex = published(env)
        env["manage"].update(MENTOR, ex.id, ex.version, {"title": "Version 2"})
        with pytest.raises(StaleVersion):
            env["manage"].update(MENTOR, ex.id, ex.version, {"title": "Conflit"})

    def test_cannot_publish_without_tests(self, env) -> None:  # type: ignore[no-untyped-def]
        ex = env["manage"].create(MENTOR, {"title": "Sans test", "student_filename": "a.py"})
        with pytest.raises(NoTests):
            env["manage"].change_status(MENTOR, ex.id, "published")

    def test_invalid_filename(self, env) -> None:  # type: ignore[no-untyped-def]
        with pytest.raises(ValidationError):
            env["manage"].create(MENTOR, {"title": "Titre ok", "student_filename": "../evil.sh"})

    def test_verify_solution_uses_executor(self, env) -> None:  # type: ignore[no-untyped-def]
        ex = published(env)
        env["manage"].update(MENTOR, ex.id, ex.version, {"solution_code": "OK"})
        assert env["manage"].verify_solution(MENTOR, ex.id)["score"] == 100

    def test_last_test_of_published_exercise_cannot_be_deleted(self, env) -> None:  # type: ignore[no-untyped-def]
        ex = published(env)
        tests = env["m"].tests
        ids = [t.id for t in tests.values() if t.exercise_id == ex.id]
        env["manage"].delete_test(MENTOR, ids[0])
        with pytest.raises(NoTests):
            env["manage"].delete_test(MENTOR, ids[1])


class TestStudent:
    def test_drafts_are_invisible(self, env) -> None:  # type: ignore[no-untyped-def]
        ex = env["manage"].create(MENTOR, {"title": "Brouillon", "student_filename": "a.py"})
        with pytest.raises(NotFound):
            env["student"].open(STUDENT, ex.id)
        assert env["student"].catalog(STUDENT) == []

    def test_workspace_exposes_only_public_tests(self, env) -> None:  # type: ignore[no-untyped-def]
        ex = published(env)
        view = env["student"].open(STUDENT, ex.id)
        assert [t.name for t in view.public_tests] == ["Base"] and view.hidden_test_count == 1
        assert view.code.startswith("def total")

    def test_submit_scores_and_consumes_attempts(self, env) -> None:  # type: ignore[no-untyped-def]
        ex = published(env, max_attempts=2)
        sub, view, used, allowed = env["student"].submit(STUDENT, ex.id, "pas bon", final=False)
        assert sub.score == 50 and used == 1 and allowed == 2
        assert view["hidden"] == {"passed": 1, "total": 2} and "secret" not in str(view["hints"])
        env["student"].submit(STUDENT, ex.id, "OK", final=False)
        with pytest.raises(AttemptsExhausted):
            env["student"].submit(STUDENT, ex.id, "OK", final=False)
        assert env["student"].catalog(STUDENT)[0].best_score == 100

    def test_code_runs_outside_any_transaction(self, env) -> None:  # type: ignore[no-untyped-def]
        """Audit M2 : aucune transaction (ni verrou PostgreSQL) n'est ouverte pendant l'exécution du code."""
        depth = {"open": 0, "during_run": []}

        class TrackingUoW(FakeUnitOfWork):
            def __call__(self):  # type: ignore[no-untyped-def]
                parent = super().__call__()

                class _Ctx:
                    def __enter__(self_inner):  # type: ignore[no-untyped-def]
                        depth["open"] += 1
                        return parent.__enter__()

                    def __exit__(self_inner, *exc):  # type: ignore[no-untyped-def]
                        depth["open"] -= 1
                        return parent.__exit__(*exc)
                return _Ctx()

        executor = env["executor"]
        original = executor.run

        def run(*a):  # type: ignore[no-untyped-def]
            depth["during_run"].append(depth["open"])
            return original(*a)

        executor.run = run
        student = uc.StudentExercises(env["repos"], TrackingUoW(), env["clock"], executor)
        ex = published(env, max_attempts=2, time_limit_minutes=1)
        student.submit(STUDENT, ex.id, "OK", final=False)
        env["clock"].advance(minutes=3)
        student.track_time(STUDENT, ex.id, 120)  # limite atteinte : soumission automatique
        assert depth["during_run"] == [0, 0]

    def test_executor_outage_consumes_nothing(self, env) -> None:  # type: ignore[no-untyped-def]
        ex = published(env, max_attempts=1)
        env["executor"].down = True
        with pytest.raises(uc.ExecutionUnavailable):
            env["student"].submit(STUDENT, ex.id, "OK", final=True)
        env["executor"].down = False
        assert env["student"].submit(STUDENT, ex.id, "OK", final=False)[2] == 1

    def test_final_submit_locks_until_mentor_reopens(self, env) -> None:  # type: ignore[no-untyped-def]
        ex = published(env, max_attempts=1)
        env["student"].submit(STUDENT, ex.id, "nope", final=True)
        with pytest.raises(WorkspaceLocked):
            env["student"].save_draft(STUDENT, ex.id, "x")
        with pytest.raises(PermissionDenied):
            env["subs"].reopen(OTHER_MENTOR, ex.id, STUDENT.id)
        env["subs"].reopen(MENTOR, ex.id, STUDENT.id)
        assert env["student"].submit(STUDENT, ex.id, "OK", final=True)[0].score == 100

    def test_inactive_or_archived_closes_submissions(self, env) -> None:  # type: ignore[no-untyped-def]
        ex = published(env)
        env["manage"].set_active(MENTOR, ex.id, False)
        with pytest.raises(SubmissionsClosed):
            env["student"].submit(STUDENT, ex.id, "OK", final=False)

    def test_opening_is_not_writing(self, env) -> None:  # type: ignore[no-untyped-def]
        ex = published(env)
        ws = env["student"].track_time(STUDENT, ex.id, 30)
        assert ws.edited_at is None and ws.time_spent_seconds == 30
        assert env["student"].save_draft(STUDENT, ex.id, "x = 1").edited_at is not None

    def test_time_limit_auto_submits_and_locks(self, env) -> None:  # type: ignore[no-untyped-def]
        ex = published(env, time_limit_minutes=1)
        env["student"].open(STUDENT, ex.id)
        env["student"].save_draft(STUDENT, ex.id, "OK")
        env["student"].track_time(STUDENT, ex.id, 50)
        env["clock"].advance(seconds=125)  # 1 min de limite + 1 min de marge réseau
        ws = env["student"].track_time(STUDENT, ex.id, 20)
        assert ws.locked and ws.final_seconds == 70
        assert env["student"].catalog(STUDENT)[0].best_score == 100

    def test_time_limit_uses_the_server_clock_not_the_browser(self, env) -> None:  # type: ignore[no-untyped-def]
        """Revue du 2026-12-18 : un élève qui bloque l'envoi du chrono ne gagne pas de temps."""
        ex = published(env, time_limit_minutes=5, max_attempts=3)
        env["student"].open(STUDENT, ex.id)  # le chrono part à l'ouverture
        env["student"].save_draft(STUDENT, ex.id, "brouillon")
        env["clock"].advance(hours=3)  # aucun envoi du chrono pendant 3 h
        with pytest.raises(uc.TimeIsUp):
            env["student"].submit(STUDENT, ex.id, "OK", final=False)
        with pytest.raises(uc.TimeIsUp):
            env["student"].save_draft(STUDENT, ex.id, "OK")
        view = env["student"].open(STUDENT, ex.id)
        assert view.workspace is not None and view.workspace.locked
        assert view.attempts_used == 1 and view.best_score != 100  # le brouillon enregistré a été soumis, pas « OK »

    def test_time_limit_allows_a_late_click_within_the_grace_period(self, env) -> None:  # type: ignore[no-untyped-def]
        ex = published(env, time_limit_minutes=5)
        env["student"].open(STUDENT, ex.id)
        env["clock"].advance(minutes=5, seconds=30)
        assert env["student"].submit(STUDENT, ex.id, "OK", final=False)[0].score == 100

    def test_time_increment_is_capped(self, env) -> None:  # type: ignore[no-untyped-def]
        ex = published(env)
        assert env["student"].track_time(STUDENT, ex.id, 100_000).time_spent_seconds == 120

    def test_record_run_is_tracking_only(self, env) -> None:  # type: ignore[no-untyped-def]
        ex = published(env)
        ws = env["student"].record_run(STUDENT, ex.id, 1, 2, "completed")
        assert ws.runs_count == 1 and env["m"].subs == {}
        with pytest.raises(ValidationError):
            env["student"].record_run(STUDENT, ex.id, 3, 2, "completed")

    def test_only_students_have_workspaces(self, env) -> None:  # type: ignore[no-untyped-def]
        ex = published(env)
        with pytest.raises(PermissionDenied):
            env["student"].submit(MENTOR, ex.id, "OK", final=False)


class TestSubmissions:
    def test_student_sees_own_filtered_view(self, env) -> None:  # type: ignore[no-untyped-def]
        ex = published(env)
        sub = env["student"].submit(STUDENT, ex.id, "nope", final=False)[0]
        _, view = env["subs"].detail(STUDENT, sub.id)
        assert view["hidden"]["total"] == 2 and "files" not in view
        with pytest.raises(NotFound):
            env["subs"].detail(Actor(uuid4(), "student"), sub.id)

    def test_mentor_sees_full_results_of_own_exercise(self, env) -> None:  # type: ignore[no-untyped-def]
        ex = published(env)
        sub = env["student"].submit(STUDENT, ex.id, "nope", final=False)[0]
        assert "files" in env["subs"].detail(MENTOR, sub.id)[1]
        with pytest.raises(PermissionDenied):
            env["subs"].detail(OTHER_MENTOR, sub.id)
        assert len(env["subs"].for_exercise(MENTOR, ex.id)) == 1

    def test_only_admin_deletes(self, env) -> None:  # type: ignore[no-untyped-def]
        ex = published(env)
        sub = env["student"].submit(STUDENT, ex.id, "nope", final=False)[0]
        with pytest.raises(PermissionDenied):
            env["subs"].delete(MENTOR, sub.id)
        env["subs"].delete(ADMIN, sub.id)
        assert env["m"].subs == {}
