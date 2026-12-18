from typing import Any

from rest_framework import serializers

from ..application.use_cases import CatalogItem, WorkspaceView
from ..domain.model import Exercise, Submission, TestFile, Workspace


def iso(dt: Any) -> str | None:
    return dt.isoformat() if dt else None


def exercise_public(ex: Exercise) -> dict[str, Any]:
    """Champs visibles par un étudiant : jamais la solution."""
    return {
        "id": str(ex.id), "title": ex.title, "short_description": ex.short_description, "instructions": ex.instructions,
        "difficulty": ex.difficulty.value, "student_filename": ex.student_filename, "max_attempts": ex.max_attempts,
        "status": ex.status.value, "is_active": ex.is_active, "time_limit_minutes": ex.time_limit_minutes,
        "hints": ex.hints, "created_at": iso(ex.created_at),
    }


def exercise_manage(ex: Exercise, *, can_edit: bool = True) -> dict[str, Any]:
    return {**exercise_public(ex), "starter_code": ex.starter_code, "solution_code": ex.solution_code if can_edit else "",
            "author_id": str(ex.author_id), "version": ex.version, "updated_at": iso(ex.updated_at), "can_edit": can_edit}


def test_file(t: TestFile, *, with_content: bool = True) -> dict[str, Any]:
    out: dict[str, Any] = {"id": str(t.id), "name": t.name, "visibility": t.visibility.value, "weight": t.weight,
                           "teacher_message": t.teacher_message}
    if with_content:
        out["content"] = t.content
    return out


def submission_summary(s: Submission) -> dict[str, Any]:
    return {"id": str(s.id), "score": s.score, "created_at": iso(s.created_at), "verification": s.verification.value,
            "status": str(s.results.get("status", "completed")), "student_id": str(s.student_id),
            "exercise_id": str(s.exercise_id)}


def workspace_state(ws: Workspace | None) -> dict[str, Any]:
    return {
        "time_spent_seconds": ws.time_spent_seconds if ws else 0, "locked": bool(ws and ws.locked),
        "started_at": iso(ws.started_at) if ws else None,  # départ du chrono du serveur (limite de temps)
        "submitted_at": iso(ws.submitted_at) if ws else None, "final_seconds": ws.final_seconds if ws else None,
        "saved_at": iso(ws.edited_at) if ws else None,
    }


def catalog_item(item: CatalogItem) -> dict[str, Any]:
    return {**exercise_public(item.exercise), "best_score": item.best_score, "attempts_used": item.attempts_used}


def workspace_view(v: WorkspaceView) -> dict[str, Any]:
    return {
        "exercise": exercise_public(v.exercise), "code": v.code, "starter_code": v.exercise.starter_code,
        "public_tests": [test_file(t) for t in v.public_tests],  # tests VISIBLES : exécutés dans le navigateur
        "hidden_test_count": v.hidden_test_count, "attempts_used": v.attempts_used,
        "attempts_allowed": v.attempts_allowed, "best_score": v.best_score,
        "submissions": [submission_summary(s) for s in v.submissions], **workspace_state(v.workspace),
    }


class ExerciseIn(serializers.Serializer[Any]):
    title = serializers.CharField(max_length=200)
    student_filename = serializers.CharField(max_length=100)
    short_description = serializers.CharField(max_length=300, required=False, allow_blank=True)
    instructions = serializers.CharField(required=False, allow_blank=True, max_length=50_000)
    difficulty = serializers.ChoiceField(choices=["easy", "medium", "hard"], required=False)
    starter_code = serializers.CharField(required=False, allow_blank=True, trim_whitespace=False, max_length=100_000)
    solution_code = serializers.CharField(required=False, allow_blank=True, trim_whitespace=False, max_length=100_000)
    max_attempts = serializers.IntegerField(min_value=1, max_value=100, required=False)
    time_limit_minutes = serializers.IntegerField(min_value=1, max_value=600, required=False, allow_null=True)
    hints = serializers.ListField(child=serializers.CharField(max_length=500), max_length=10, required=False)


class ExerciseUpdateIn(ExerciseIn):
    version = serializers.IntegerField(min_value=1)


class TestFileIn(serializers.Serializer[Any]):
    name = serializers.CharField(max_length=100)
    content = serializers.CharField(trim_whitespace=False, max_length=100_000)
    visibility = serializers.ChoiceField(choices=["public", "hidden"], required=False)
    weight = serializers.IntegerField(min_value=1, max_value=100, required=False)
    teacher_message = serializers.CharField(max_length=500, required=False, allow_blank=True)


class StatusIn(serializers.Serializer[Any]):
    status = serializers.ChoiceField(choices=["draft", "published", "archived"])


class ActiveIn(serializers.Serializer[Any]):
    is_active = serializers.BooleanField()


class CodeIn(serializers.Serializer[Any]):
    code = serializers.CharField(allow_blank=True, trim_whitespace=False, max_length=100_000)


class SubmitIn(CodeIn):
    final = serializers.BooleanField(default=False)


class TimeIn(serializers.Serializer[Any]):
    seconds = serializers.IntegerField(min_value=1, max_value=120)


class RunIn(serializers.Serializer[Any]):
    passed = serializers.IntegerField(min_value=0)
    total = serializers.IntegerField(min_value=0)
    status = serializers.CharField(max_length=30)
