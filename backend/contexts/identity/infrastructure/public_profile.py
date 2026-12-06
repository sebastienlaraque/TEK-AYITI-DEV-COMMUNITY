"""Profil public : informations non sensibles et activité (lecture des autres contextes par leurs modèles)."""

from typing import Any
from uuid import UUID

from django.apps import apps
from django.db.models import Max

from shared.domain.errors import NotFound

from .models import User


def public_profile(user_id: UUID) -> dict[str, Any]:
    u = User.objects.filter(pk=user_id, status="active").first()
    if u is None:
        raise NotFound("Profil introuvable.")
    submission = apps.get_model("exercises", "Submission")
    project = apps.get_model("projects", "Project")
    topic = apps.get_model("community", "Topic")
    best = list(submission.objects.filter(student_id=u.pk).values("exercise_id").annotate(best=Max("score"))
                .values_list("best", flat=True))
    projects = [{"id": str(p.id), "title": p.title, "summary": p.summary, "tech": p.tech}
                for p in project.objects.filter(owner_id=u.pk, status="published", hidden=False).order_by("-updated_at")[:12]]
    return {
        "id": str(u.pk), "full_name": u.full_name, "role": u.role, "bio": u.bio, "group_name": u.group_name,
        "avatar_version": u.avatar_version, "created_at": u.created_at,
        "stats": {
            "exercises_done": sum(1 for b in best if b == 100), "points": sum(best),
            "authored_exercises": apps.get_model("exercises", "Exercise").objects.filter(
                author_id=u.pk, status="published").count(),
            "topics": topic.objects.filter(author_id=u.pk, hidden=False).count(), "projects": len(projects),
        },
        "projects": projects,
    }
