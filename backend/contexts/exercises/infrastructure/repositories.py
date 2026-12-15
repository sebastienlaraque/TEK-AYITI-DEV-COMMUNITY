from uuid import UUID

from django.contrib.auth import get_user_model
from django.db.models import Count, Max, Q
from django.utils import timezone

from ..domain.model import Difficulty, Exercise, ExerciseStatus, Submission, TestFile, Verification, Visibility, Workspace
from . import models as m

_EX_FIELDS = ("title", "short_description", "instructions", "starter_code", "solution_code", "student_filename",
              "max_attempts", "is_active", "time_limit_minutes", "hints", "version", "created_at", "updated_at")
_WS_FIELDS = ("code", "time_spent_seconds", "started_at", "edited_at", "submitted_at", "final_seconds", "locked",
              "extra_attempts", "runs_count", "last_run_at", "last_run_passed", "last_run_total", "last_run_status")


def _exercise(row: m.Exercise) -> Exercise:
    return Exercise(id=row.id, author_id=row.author_id, difficulty=Difficulty(row.difficulty),
                    status=ExerciseStatus(row.status), **{f: getattr(row, f) for f in _EX_FIELDS})


def _test(row: m.TestFile) -> TestFile:
    return TestFile(id=row.id, exercise_id=row.exercise_id, name=row.name, content=row.content,
                    visibility=Visibility(row.visibility), weight=row.weight, teacher_message=row.teacher_message)


def _workspace(row: m.Workspace) -> Workspace:
    return Workspace(student_id=row.student_id, exercise_id=row.exercise_id, updated_at=row.updated_at,
                     **{f: getattr(row, f) for f in _WS_FIELDS})


def _submission(row: m.Submission) -> Submission:
    return Submission(id=row.id, student_id=row.student_id, exercise_id=row.exercise_id, code=row.code, score=row.score,
                      results=row.results, verification=Verification(row.verification), created_at=row.created_at)


def student_names(ids: set[UUID]) -> dict[UUID, tuple[str, str]]:
    """Noms et e-mails des étudiants (vues professeur uniquement)."""
    rows = get_user_model().objects.filter(pk__in=ids).values_list("id", "full_name", "email")
    return {pk: (name, email) for pk, name, email in rows}


class DjangoExerciseRepository:
    def get(self, exercise_id: UUID) -> Exercise | None:
        row = m.Exercise.objects.filter(pk=exercise_id).first()
        return _exercise(row) if row else None

    def add(self, exercise: Exercise) -> None:
        row = m.Exercise.objects.create(
            id=exercise.id, author_id=exercise.author_id, difficulty=exercise.difficulty.value, status=exercise.status.value,
            **{f: getattr(exercise, f) for f in _EX_FIELDS if f not in ("created_at", "updated_at")},
        )
        exercise.created_at, exercise.updated_at = row.created_at, row.updated_at

    def save(self, exercise: Exercise, expected_version: int) -> bool:
        values = {f: getattr(exercise, f) for f in _EX_FIELDS if f not in ("created_at", "updated_at")}
        updated = m.Exercise.objects.filter(pk=exercise.id, version=expected_version).update(
            difficulty=exercise.difficulty.value, status=exercise.status.value, **values)
        return updated == 1

    def delete(self, exercise_id: UUID) -> None:
        """Suppression douce : l'exercice disparaît des listes, ses soumissions et résultats restent."""
        m.Exercise.objects.filter(pk=exercise_id).update(deleted_at=timezone.now(), is_active=False)

    def list(self, *, statuses: list[str] | None, author_id: UUID | None, search: str | None) -> list[Exercise]:
        qs = m.Exercise.objects.all()
        if statuses:
            qs = qs.filter(status__in=statuses)
        if author_id:
            qs = qs.filter(author_id=author_id)
        if search:
            qs = qs.filter(Q(title__icontains=search) | Q(short_description__icontains=search))
        return [_exercise(r) for r in qs[:500]]


class DjangoTestFileRepository:
    def get(self, test_id: UUID) -> TestFile | None:
        row = m.TestFile.objects.filter(pk=test_id).first()
        return _test(row) if row else None

    def for_exercise(self, exercise_id: UUID, visibility: str | None = None) -> list[TestFile]:
        qs = m.TestFile.objects.filter(exercise_id=exercise_id)
        if visibility:
            qs = qs.filter(visibility=visibility)
        return [_test(r) for r in qs]

    def count(self, exercise_id: UUID) -> int:
        return m.TestFile.objects.filter(exercise_id=exercise_id).count()

    def add(self, test: TestFile) -> None:
        m.TestFile.objects.create(id=test.id, exercise_id=test.exercise_id, name=test.name, content=test.content,
                                  visibility=test.visibility.value, weight=test.weight, teacher_message=test.teacher_message)

    def save(self, test: TestFile) -> None:
        m.TestFile.objects.filter(pk=test.id).update(name=test.name, content=test.content, visibility=test.visibility.value,
                                                      weight=test.weight, teacher_message=test.teacher_message)

    def delete(self, test_id: UUID) -> None:
        m.TestFile.objects.filter(pk=test_id).delete()


class DjangoWorkspaceRepository:
    def get(self, student_id: UUID, exercise_id: UUID) -> Workspace | None:
        row = m.Workspace.objects.filter(student_id=student_id, exercise_id=exercise_id).first()
        return _workspace(row) if row else None

    def get_for_update(self, student_id: UUID, exercise_id: UUID, starter_code: str) -> Workspace:
        m.Workspace.objects.get_or_create(student_id=student_id, exercise_id=exercise_id, defaults={"code": starter_code})
        row = m.Workspace.objects.select_for_update().get(student_id=student_id, exercise_id=exercise_id)
        return _workspace(row)

    def save(self, workspace: Workspace) -> None:
        m.Workspace.objects.filter(student_id=workspace.student_id, exercise_id=workspace.exercise_id).update(
            **{f: getattr(workspace, f) for f in _WS_FIELDS})

    def for_exercise(self, exercise_id: UUID) -> list[Workspace]:
        return [_workspace(r) for r in m.Workspace.objects.filter(exercise_id=exercise_id)]

    def replace_code_if(self, student_id: UUID, exercise_id: UUID, expected: str, new: str) -> bool:
        return bool(m.Workspace.objects.filter(student_id=student_id, exercise_id=exercise_id, code=expected,
                                               locked=False).update(code=new))


class DjangoSubmissionRepository:
    def get(self, submission_id: UUID) -> Submission | None:
        row = m.Submission.objects.filter(pk=submission_id).first()
        return _submission(row) if row else None

    def add(self, submission: Submission) -> None:
        m.Submission.objects.create(id=submission.id, student_id=submission.student_id, exercise_id=submission.exercise_id,
                                    code=submission.code, score=submission.score, results=submission.results,
                                    verification=submission.verification.value,
                                    created_at=submission.created_at or timezone.now())

    def delete(self, submission_id: UUID) -> None:
        m.Submission.objects.filter(pk=submission_id).delete()

    def count(self, student_id: UUID, exercise_id: UUID) -> int:
        return m.Submission.objects.filter(student_id=student_id, exercise_id=exercise_id).count()

    def for_student(self, student_id: UUID, exercise_id: UUID | None = None) -> list[Submission]:
        qs = m.Submission.objects.filter(student_id=student_id)
        if exercise_id:
            qs = qs.filter(exercise_id=exercise_id)
        return [_submission(r) for r in qs]

    def for_exercise(self, exercise_id: UUID) -> list[Submission]:
        return [_submission(r) for r in m.Submission.objects.filter(exercise_id=exercise_id)[:1000]]

    def best_scores(self, student_id: UUID) -> dict[UUID, tuple[int, int]]:
        rows = (m.Submission.objects.filter(student_id=student_id).values("exercise_id")
                .annotate(best=Max("score"), n=Count("id")))
        return {r["exercise_id"]: (r["best"], r["n"]) for r in rows}
