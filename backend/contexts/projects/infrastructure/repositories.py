from uuid import UUID

from django.contrib.auth import get_user_model
from django.db.models import Count, Q, QuerySet
from django.utils import timezone

from ..domain.model import Feedback, Project, ProjectStatus
from ..domain.ports import Owner
from . import models as m

_FIELDS = ("title", "summary", "description", "repo_url", "demo_url", "tech", "hidden", "created_at", "updated_at")


def _annotated() -> QuerySet[m.Project]:
    return m.Project.objects.annotate(n_stars=Count("stars", distinct=True), n_feedback=Count("feedback", distinct=True))


def _project(r: m.Project) -> Project:
    return Project(id=r.id, owner_id=r.owner_id, status=ProjectStatus(r.status), star_count=getattr(r, "n_stars", 0),
                   feedback_count=getattr(r, "n_feedback", 0), **{f: getattr(r, f) for f in _FIELDS})


class DjangoProjectRepository:
    def get(self, project_id: UUID) -> Project | None:
        r = _annotated().filter(pk=project_id).first()
        return _project(r) if r else None

    def add(self, p: Project) -> None:
        m.Project.objects.create(id=p.id, owner_id=p.owner_id, status=p.status.value, **{f: getattr(p, f) for f in _FIELDS})

    def save(self, p: Project) -> None:
        m.Project.objects.filter(pk=p.id).update(status=p.status.value, **{f: getattr(p, f) for f in _FIELDS})

    def delete(self, project_id: UUID) -> None:
        m.Project.objects.filter(pk=project_id).delete()

    def search(self, *, search: str | None, tech: str | None, owner_id: UUID | None, include_hidden: bool,
               viewer_id: UUID, offset: int, limit: int) -> tuple[list[Project], int]:
        qs = _annotated()
        if owner_id is not None:
            qs = qs.filter(owner_id=owner_id)
        else:
            visible = Q(status="published", hidden=False) | Q(owner_id=viewer_id)
            qs = qs.filter(visible | Q(status="published")) if include_hidden else qs.filter(visible)
        if search:
            qs = qs.filter(Q(title__icontains=search) | Q(summary__icontains=search))
        if tech:
            qs = qs.filter(tech__icontains=tech)
        return [_project(r) for r in qs.order_by("-updated_at")[offset:offset + limit]], qs.count()

    def toggle_star(self, project_id: UUID, user_id: UUID) -> bool:
        deleted, _ = m.Star.objects.filter(project_id=project_id, user_id=user_id).delete()
        if deleted:
            return False
        # get_or_create : un double clic (deux requêtes simultanées) ne déclenche plus d'erreur d'unicité (500).
        m.Star.objects.get_or_create(project_id=project_id, user_id=user_id)
        return True

    def starred_by(self, user_id: UUID, ids: list[UUID]) -> set[UUID]:
        return set(m.Star.objects.filter(user_id=user_id, project_id__in=ids).values_list("project_id", flat=True))


def _fb(r: m.Feedback) -> Feedback:
    return Feedback(id=r.id, project_id=r.project_id, author_id=r.author_id, body=r.body, created_at=r.created_at)


class DjangoFeedbackRepository:
    def get(self, feedback_id: UUID) -> Feedback | None:
        r = m.Feedback.objects.filter(pk=feedback_id).first()
        return _fb(r) if r else None

    def for_project(self, project_id: UUID) -> list[Feedback]:
        return [_fb(r) for r in m.Feedback.objects.filter(project_id=project_id)]

    def add(self, f: Feedback) -> None:
        m.Feedback.objects.create(id=f.id, project_id=f.project_id, author_id=f.author_id, body=f.body,
                                  created_at=f.created_at or timezone.now())

    def delete(self, feedback_id: UUID) -> None:
        m.Feedback.objects.filter(pk=feedback_id).delete()


class DjangoPeople:
    def owners(self, ids: set[UUID]) -> dict[UUID, Owner]:
        rows = get_user_model().objects.filter(pk__in=ids).values_list("id", "full_name", "role", "avatar_version")
        return {i: Owner(id=i, full_name=n, role=r, avatar_version=v) for i, n, r, v in rows}
