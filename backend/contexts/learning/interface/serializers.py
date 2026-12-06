from typing import Any

from rest_framework import serializers

from ..domain.model import ExerciseProgress, Folder, LeaderboardRow, ProgressSummary
from ..domain.ports import PersonRef, TeacherRow


class FolderIn(serializers.Serializer):  # type: ignore[type-arg]
    name = serializers.CharField(max_length=100)
    parent_id = serializers.UUIDField(required=False, allow_null=True)


class FolderUpdateIn(serializers.Serializer):  # type: ignore[type-arg]
    name = serializers.CharField(max_length=100, required=False)
    parent_id = serializers.UUIDField(required=False, allow_null=True)
    position = serializers.IntegerField(required=False, min_value=0, max_value=10_000)


class PlacementIn(serializers.Serializer):  # type: ignore[type-arg]
    folder_id = serializers.UUIDField(allow_null=True)


def folder(f: Folder, counts: tuple[int, int] = (0, 0), *, can_edit: bool = False) -> dict[str, Any]:
    return {"id": str(f.id), "name": f.name, "parent_id": str(f.parent_id) if f.parent_id else None,
            "position": f.position, "done": counts[0], "total": counts[1], "can_edit": can_edit}


def progress(p: ExerciseProgress) -> dict[str, Any]:
    return {"exercise_id": str(p.exercise_id), "title": p.title, "difficulty": p.difficulty, "status": p.status,
            "is_active": p.is_active, "max_attempts": p.max_attempts,
            "folder_id": str(p.folder_id) if p.folder_id else None, "best_score": p.best_score, "attempts": p.attempts,
            "state": p.state.value, "time_spent_seconds": p.time_spent_seconds,
            "last_submission_at": p.last_submission_at}


def summary(s: ProgressSummary) -> dict[str, Any]:
    return {"total": s.total, "done": s.done, "in_progress": s.in_progress, "points": s.points,
            "average_best": s.average_best, "time_spent_seconds": s.time_spent_seconds, "percent": s.percent}


def leader(r: LeaderboardRow, me: Any = None) -> dict[str, Any]:
    return {"rank": r.rank, "student_id": str(r.student_id), "full_name": r.full_name, "group_name": r.group_name,
            "points": r.points, "done": r.done, "attempted": r.attempted, "me": r.student_id == me}


def person(p: PersonRef) -> dict[str, Any]:
    return {"id": str(p.id), "full_name": p.full_name, "email": p.email, "status": p.status, "group_name": p.group_name,
            "created_at": p.created_at, "last_activity_at": p.last_activity_at}


def teacher(t: TeacherRow) -> dict[str, Any]:
    return {**person(t.person), "role": t.person.role, "exercises_total": t.exercises_total, "published": t.published,
            "drafts": t.drafts, "archived": t.archived, "submissions_received": t.submissions_received,
            "students_reached": t.students_reached, "average_score": t.average_score}
