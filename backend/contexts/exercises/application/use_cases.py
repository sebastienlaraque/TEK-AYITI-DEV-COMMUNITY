"""Use cases Exercises. Transactions via UnitOfWork ; exécution du code via le port CodeExecutor (service séparé)."""

import contextlib
from dataclasses import dataclass, field, fields
from typing import Any
from uuid import UUID

from shared.application.permissions import require_staff
from shared.application.ports import Clock, UnitOfWork
from shared.domain.errors import NotFound, PermissionDenied, ServiceUnavailable, ValidationError
from shared.domain.ids import new_id

from ..domain.grading import ExecutionResult, student_view
from ..domain.model import (
    Actor,
    AttemptsExhausted,
    Difficulty,
    Exercise,
    ExerciseStatus,
    NoTests,
    StaleVersion,
    Submission,
    TestFile,
    TimeIsUp,
    Verification,
    Visibility,
    Workspace,
    same_code,
)
from ..domain.ports import (
    CodeExecutor,
    ExecutorUnavailable,
    ExerciseRepository,
    SubmissionRepository,
    TestFileRepository,
    WorkspaceRepository,
)


class ExecutionUnavailable(ServiceUnavailable):
    """Panne du service d'exécution (HTTP 503) : aucune tentative consommée."""

    code = "execution_unavailable"
    default_message = "Le service d'exécution est indisponible. Aucune tentative n'a été consommée."


@dataclass
class Repos:
    exercises: ExerciseRepository
    tests: TestFileRepository
    workspaces: WorkspaceRepository
    submissions: SubmissionRepository


def _require_student(actor: Actor) -> None:
    if actor.role != "student":
        raise PermissionDenied("Réservé aux étudiants.")


def _exercise(repos: Repos, exercise_id: UUID) -> Exercise:
    ex = repos.exercises.get(exercise_id)
    if ex is None:
        raise NotFound("Exercice introuvable.")
    return ex


def _visible_exercise(repos: Repos, exercise_id: UUID) -> Exercise:
    ex = _exercise(repos, exercise_id)
    if not ex.visible_to_students:
        raise NotFound("Exercice introuvable.")  # un brouillon n'existe pas pour un étudiant
    return ex


def _managed_exercise(repos: Repos, actor: Actor, exercise_id: UUID) -> Exercise:
    require_staff(actor)
    ex = _exercise(repos, exercise_id)
    ex.ensure_managed_by(actor)
    return ex


# =========================================================================== gestion (mentor / admin)
EDITABLE = ("title", "short_description", "instructions", "difficulty", "starter_code", "solution_code",
            "student_filename", "max_attempts", "time_limit_minutes", "hints")


class ManageExercises:
    def __init__(self, repos: Repos, uow: UnitOfWork, executor: CodeExecutor) -> None:
        self.r, self.uow, self.executor = repos, uow, executor

    def create(self, actor: Actor, data: dict[str, Any]) -> Exercise:
        require_staff(actor)
        values = {k: v for k, v in data.items() if k in EDITABLE}
        if "difficulty" in values:
            values["difficulty"] = Difficulty(values["difficulty"])
        ex = Exercise(id=new_id(), author_id=actor.id, **values)
        with self.uow():
            self.r.exercises.add(ex)
        return ex

    def get(self, actor: Actor, exercise_id: UUID) -> tuple[Exercise, list[TestFile], bool]:
        """Vue de gestion : tout mentor peut consulter ; can_edit indique s'il peut modifier."""
        require_staff(actor)
        ex = _exercise(self.r, exercise_id)
        return ex, self.r.tests.for_exercise(ex.id), ex.can_be_managed_by(actor)

    def list(self, actor: Actor, *, mine: bool = False, search: str | None = None) -> list[Exercise]:
        require_staff(actor)
        return self.r.exercises.list(statuses=None, author_id=actor.id if mine else None, search=search)

    def update(self, actor: Actor, exercise_id: UUID, version: int, data: dict[str, Any]) -> Exercise:
        """Mise à jour PARTIELLE : seuls les champs envoyés changent (bug n°1 de l'ancien projet)."""
        with self.uow():
            ex = _managed_exercise(self.r, actor, exercise_id)
            if ex.version != version:
                raise StaleVersion()
            old_starter = ex.starter_code
            for key in EDITABLE:
                if key in data:
                    setattr(ex, key, Difficulty(data[key]) if key == "difficulty" else data[key])
            ex.validate()
            ex.version += 1
            if not self.r.exercises.save(ex, expected_version=version):
                raise StaleVersion()
            if not same_code(old_starter, ex.starter_code):
                self._sync_untouched_workspaces(ex.id, old_starter, ex.starter_code)
        return ex

    def _sync_untouched_workspaces(self, exercise_id: UUID, old: str, new: str) -> int:
        """Les étudiants qui n'ont encore rien écrit (code = ancien code de départ) reçoivent le nouveau ;
        un code modifié par l'étudiant n'est jamais touché."""
        updated = 0
        for ws in self.r.workspaces.for_exercise(exercise_id):
            if not ws.locked and same_code(ws.code, old):
                updated += self.r.workspaces.replace_code_if(ws.student_id, exercise_id, ws.code, new)
        return updated

    def change_status(self, actor: Actor, exercise_id: UUID, status: str) -> Exercise:
        try:
            new_status = ExerciseStatus(status)
        except ValueError as exc:
            raise ValidationError("Statut inconnu.", details={"status": ["invalid"]}) from exc
        with self.uow():
            ex = _managed_exercise(self.r, actor, exercise_id)
            ex.change_status(new_status, self.r.tests.count(ex.id))
            ex.version += 1
            self.r.exercises.save(ex, expected_version=ex.version - 1)
        return ex

    def set_active(self, actor: Actor, exercise_id: UUID, active: bool) -> Exercise:
        with self.uow():
            ex = _managed_exercise(self.r, actor, exercise_id)
            ex.is_active = active
            ex.version += 1
            self.r.exercises.save(ex, expected_version=ex.version - 1)
        return ex

    def delete(self, actor: Actor, exercise_id: UUID) -> None:
        with self.uow():
            ex = _managed_exercise(self.r, actor, exercise_id)
            self.r.exercises.delete(ex.id)

    def delete_all(self, actor: Actor) -> None:
        require_staff(actor)
        with self.uow():
            exercises = self.r.exercises.list(statuses=None, author_id=actor.id, search=None)
            for ex in exercises:
                if ex.can_be_managed_by(actor):
                    self.r.exercises.delete(ex.id)

    # ----------------------------------------------------------------- fichiers de test
    def add_test(self, actor: Actor, exercise_id: UUID, data: dict[str, Any]) -> TestFile:
        with self.uow():
            ex = _managed_exercise(self.r, actor, exercise_id)
            test = TestFile(id=new_id(), exercise_id=ex.id, name=data["name"], content=data["content"],
                            visibility=Visibility(data.get("visibility", "public")), weight=int(data.get("weight", 1)),
                            teacher_message=data.get("teacher_message", ""))
            self.r.tests.add(test)
        return test

    def update_test(self, actor: Actor, test_id: UUID, data: dict[str, Any]) -> TestFile:
        with self.uow():
            test = self.r.tests.get(test_id)
            if test is None:
                raise NotFound("Fichier de test introuvable.")
            _managed_exercise(self.r, actor, test.exercise_id)
            values = {f.name: getattr(test, f.name) for f in fields(test)}
            values.update({k: v for k, v in data.items() if k in ("name", "content", "weight", "teacher_message")})
            if "visibility" in data:
                values["visibility"] = Visibility(data["visibility"])
            updated = TestFile(**values)
            self.r.tests.save(updated)
        return updated

    def delete_test(self, actor: Actor, test_id: UUID) -> None:
        with self.uow():
            test = self.r.tests.get(test_id)
            if test is None:
                raise NotFound("Fichier de test introuvable.")
            ex = _managed_exercise(self.r, actor, test.exercise_id)
            if ex.status is ExerciseStatus.PUBLISHED and self.r.tests.count(ex.id) <= 1:
                raise NoTests("Un exercice publié doit garder au moins un fichier de test.")
            self.r.tests.delete(test_id)

    def verify_solution(self, actor: Actor, exercise_id: UUID) -> dict[str, Any]:
        """Exécute la solution de référence sur tous les tests (contrôle avant publication)."""
        ex = _managed_exercise(self.r, actor, exercise_id)
        tests = self.r.tests.for_exercise(ex.id)
        if not tests:
            raise NoTests()
        if not ex.solution_code.strip():
            raise ValidationError("Ajoutez une solution de référence avant de la vérifier.",
                                  details={"solution_code": ["required"]})
        result = _execute(self.executor, ex, ex.solution_code, tests)
        return {"score": result.score(), "result": result.snapshot()}


def _execute(executor: CodeExecutor, ex: Exercise, code: str, tests: list[TestFile]) -> ExecutionResult:
    try:
        result = executor.run(ex.student_filename, code, tests)
    except ExecutorUnavailable as exc:
        raise ExecutionUnavailable() from exc
    if result.status == "infrastructure_error":
        raise ExecutionUnavailable()
    return result


# =========================================================================== espace étudiant
@dataclass
class CatalogItem:
    exercise: Exercise
    best_score: int | None
    attempts_used: int


@dataclass
class WorkspaceView:
    exercise: Exercise
    code: str
    public_tests: list[TestFile]
    hidden_test_count: int
    attempts_used: int
    attempts_allowed: int
    best_score: int | None
    submissions: list[Submission]
    workspace: Workspace | None
    extra: dict[str, Any] = field(default_factory=dict)


class StudentExercises:
    def __init__(self, repos: Repos, uow: UnitOfWork, clock: Clock, executor: CodeExecutor) -> None:
        self.r, self.uow, self.clock, self.executor = repos, uow, clock, executor

    def catalog(self, actor: Actor, search: str | None = None) -> list[CatalogItem]:
        statuses = ["published", "archived"]
        best = self.r.submissions.best_scores(actor.id) if actor.role == "student" else {}
        return [CatalogItem(ex, *(best.get(ex.id) or (None, 0)))
                for ex in self.r.exercises.list(statuses=statuses, author_id=None, search=search)]

    def open(self, actor: Actor, exercise_id: UUID) -> WorkspaceView:
        _require_student(actor)
        ex = _visible_exercise(self.r, exercise_id)
        if ex.time_limit_minutes:
            self._start_or_expire(actor, ex)  # ouvrir un exercice chronométré lance le chrono du serveur
        ws = self.r.workspaces.get(actor.id, ex.id)
        subs = self.r.submissions.for_student(actor.id, ex.id)
        tests = self.r.tests.for_exercise(ex.id)
        public = [t for t in tests if t.visibility is Visibility.PUBLIC]  # exécutés dans le navigateur (Pyodide)
        return WorkspaceView(
            exercise=ex, code=ws.code if ws else ex.starter_code, public_tests=public,
            hidden_test_count=len(tests) - len(public), attempts_used=len(subs),
            attempts_allowed=ex.max_attempts + (ws.extra_attempts if ws else 0),
            best_score=max((s.score for s in subs), default=None), submissions=subs, workspace=ws,
        )

    def save_draft(self, actor: Actor, exercise_id: UUID, code: str) -> Workspace:
        _require_student(actor)
        self._refuse_if_time_is_up(actor, exercise_id)
        with self.uow():
            ex = _visible_exercise(self.r, exercise_id)
            ws = self.r.workspaces.get_for_update(actor.id, ex.id, ex.starter_code)
            ws.save_code(code, self.clock.now())
            self.r.workspaces.save(ws)
        return ws

    def track_time(self, actor: Actor, exercise_id: UUID, seconds: int) -> Workspace:
        """Chronomètre indicatif du navigateur. La limite elle-même se mesure sur l'horloge du serveur
        (Workspace.time_is_up) : à son terme, soumission automatique du code enregistré puis verrouillage.

        Le code est exécuté HORS transaction : aucune connexion ni verrou PostgreSQL n'est gardé pendant
        l'exécution (audit M2). Le travail est verrouillé avant l'exécution, la soumission enregistrée après.
        """
        _require_student(actor)
        auto: tuple[Exercise, str, list[TestFile]] | None = None
        with self.uow():
            ex = _visible_exercise(self.r, exercise_id)
            ws = self.r.workspaces.get_for_update(actor.id, ex.id, ex.starter_code)
            if ws.add_time(seconds, self.clock.now(), ex.time_limit_minutes):
                auto = self._lock_for_time(actor, ex, ws)
            self.r.workspaces.save(ws)
        self._auto_submit(actor, auto)
        return ws

    # ---- limite de temps (horloge du serveur) ---------------------------------------------------
    def _start_or_expire(self, actor: Actor, ex: Exercise) -> bool:
        """Lance le chrono à la première ouverture ; renvoie True si le temps vient d'expirer ou avait expiré."""
        auto: tuple[Exercise, str, list[TestFile]] | None = None
        now = self.clock.now()
        with self.uow():
            ws = self.r.workspaces.get_for_update(actor.id, ex.id, ex.starter_code)
            if ws.locked:
                return ws.time_is_up(now, ex.time_limit_minutes)
            ws.start_clock(now)
            expired = ws.time_is_up(now, ex.time_limit_minutes)
            if expired:
                auto = self._lock_for_time(actor, ex, ws)
            self.r.workspaces.save(ws)
        self._auto_submit(actor, auto)
        return expired

    def _refuse_if_time_is_up(self, actor: Actor, exercise_id: UUID) -> None:
        ex = _visible_exercise(self.r, exercise_id)
        if ex.time_limit_minutes and self._start_or_expire(actor, ex):
            raise TimeIsUp()

    def _lock_for_time(self, actor: Actor, ex: Exercise, ws: Workspace) -> tuple[Exercise, str, list[TestFile]] | None:
        """Verrouille le travail ; renvoie de quoi soumettre le dernier brouillon s'il reste une tentative."""
        auto = None
        if ex.status is ExerciseStatus.PUBLISHED and ex.is_active \
                and self.r.submissions.count(actor.id, ex.id) < ws.attempts_allowed(ex):
            tests = self.r.tests.for_exercise(ex.id)
            if tests:
                auto = (ex, ws.code, tests)
        ws.lock(self.clock.now())
        return auto

    def _auto_submit(self, actor: Actor, auto: tuple[Exercise, str, list[TestFile]] | None) -> None:
        if auto is None:
            return
        ex, code, tests = auto
        with contextlib.suppress(ExecutionUnavailable):  # verrouillé quand même : le mentor pourra rouvrir
            result = _execute(self.executor, ex, code, tests)
            with self.uow():
                ws = self.r.workspaces.get_for_update(actor.id, ex.id, ex.starter_code)
                if self.r.submissions.count(actor.id, ex.id) < ws.attempts_allowed(ex):
                    self._record_submission(actor, ex, code, result)

    def record_run(self, actor: Actor, exercise_id: UUID, passed: int, total: int, status: str) -> Workspace:
        """Résultat d'un « Exécuter » fait dans le navigateur (client_reported) : suivi du mentor, jamais une note."""
        _require_student(actor)
        if not (0 <= passed <= total <= 10_000):
            raise ValidationError("Résultat d'exécution invalide.", details={"passed": ["range"]})
        with self.uow():
            ex = _visible_exercise(self.r, exercise_id)
            ws = self.r.workspaces.get_for_update(actor.id, ex.id, ex.starter_code)
            ws.record_run(passed, total, status, self.clock.now())
            self.r.workspaces.save(ws)
        return ws

    def submit(self, actor: Actor, exercise_id: UUID, code: str, final: bool) -> tuple[Submission, dict[str, Any], int, int]:
        """Tous les tests (cachés compris) dans le service d'exécution ; une tentative consommée.

        Trois temps (audit M2) : contrôles dans une transaction courte, exécution SANS transaction ni verrou
        (plusieurs secondes), puis enregistrement dans une seconde transaction qui revérifie le quota et le
        verrouillage : deux soumissions simultanées ne dépassent jamais le nombre de tentatives.

        Renvoie (soumission, vue étudiante, tentatives utilisées, tentatives autorisées).
        """
        _require_student(actor)
        self._refuse_if_time_is_up(actor, exercise_id)  # trop tard : le dernier brouillon est soumis à la place

        def check() -> tuple[Exercise, Workspace, int]:
            ex = _visible_exercise(self.r, exercise_id)
            ex.ensure_accepts_submissions()
            ws = self.r.workspaces.get_for_update(actor.id, ex.id, ex.starter_code)  # verrou : pas de dépassement de quota
            ws.ensure_unlocked()
            used = self.r.submissions.count(actor.id, ex.id)
            if used >= ws.attempts_allowed(ex):
                raise AttemptsExhausted()
            return ex, ws, used

        with self.uow():
            ex, _, _ = check()
            tests = self.r.tests.for_exercise(ex.id)
            if not tests:
                raise NoTests()
        result = _execute(self.executor, ex, code, tests)  # lève avant toute écriture si panne
        with self.uow():
            ex, ws, used = check()  # l'état a pu changer pendant l'exécution
            sub = self._record_submission(actor, ex, code, result)
            ws.save_code(code, self.clock.now())
            passed, total = result.counts()
            ws.record_run(passed, total, result.status, self.clock.now(), counts_as_run=False)
            if final:
                ws.lock(self.clock.now())
            self.r.workspaces.save(ws)
        return sub, student_view(result, sub.score), used + 1, ws.attempts_allowed(ex)

    def _record_submission(self, actor: Actor, ex: Exercise, code: str, result: ExecutionResult) -> Submission:
        sub = Submission(id=new_id(), student_id=actor.id, exercise_id=ex.id, code=code, score=result.score(),
                         results=result.snapshot(), verification=Verification.SERVER, created_at=self.clock.now())
        self.r.submissions.add(sub)
        return sub


# =========================================================================== soumissions
class Submissions:
    def __init__(self, repos: Repos, uow: UnitOfWork) -> None:
        self.r, self.uow = repos, uow

    def detail(self, actor: Actor, submission_id: UUID) -> tuple[Submission, dict[str, Any]]:
        sub = self.r.submissions.get(submission_id)
        if sub is None:
            raise NotFound("Soumission introuvable.")
        result = ExecutionResult.from_snapshot(sub.results)
        if actor.role == "student":
            if sub.student_id != actor.id:
                raise NotFound("Soumission introuvable.")  # ne révèle pas son existence
            return sub, student_view(result, sub.score)
        ex = _exercise(self.r, sub.exercise_id)
        if not ex.can_be_managed_by(actor):
            raise PermissionDenied("Cette soumission concerne l'exercice d'un collègue.")
        return sub, sub.results

    def for_exercise(self, actor: Actor, exercise_id: UUID) -> list[Submission]:
        _managed_exercise(self.r, actor, exercise_id)
        return self.r.submissions.for_exercise(exercise_id)

    def live(self, actor: Actor, exercise_id: UUID) -> tuple[Exercise, list[Workspace], dict[UUID, tuple[int, int]]]:
        """Suivi en direct : code en cours de chaque étudiant, dernier essai, meilleur score et nombre de tentatives."""
        ex = _managed_exercise(self.r, actor, exercise_id)
        best: dict[UUID, tuple[int, int]] = {}
        for sub in self.r.submissions.for_exercise(exercise_id):
            score, n = best.get(sub.student_id, (0, 0))
            best[sub.student_id] = (max(score, sub.score), n + 1)
        return ex, self.r.workspaces.for_exercise(exercise_id), best

    def reopen(self, actor: Actor, exercise_id: UUID, student_id: UUID) -> Workspace:
        """Le mentor rouvre le travail d'un étudiant et lui accorde une tentative supplémentaire."""
        with self.uow():
            ex = _managed_exercise(self.r, actor, exercise_id)
            ws = self.r.workspaces.get_for_update(student_id, ex.id, ex.starter_code)
            ws.reopen()
            self.r.workspaces.save(ws)
        return ws

    def delete(self, actor: Actor, submission_id: UUID) -> None:
        if not actor.is_admin:
            raise PermissionDenied()
        with self.uow():
            if self.r.submissions.get(submission_id) is None:
                raise NotFound("Soumission introuvable.")
            self.r.submissions.delete(submission_id)
