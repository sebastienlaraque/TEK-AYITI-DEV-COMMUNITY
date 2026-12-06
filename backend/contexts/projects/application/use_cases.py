"""Use cases Projects."""

from dataclasses import dataclass
from uuid import UUID

from shared.application.ports import Clock, UnitOfWork
from shared.domain.actor import Actor
from shared.domain.errors import NotFound, PermissionDenied
from shared.domain.ids import new_id

from ..domain.model import Feedback, Project
from ..domain.ports import FeedbackRepository, ProjectRepository


@dataclass
class ProjectInput:
    title: str
    summary: str
    description: str = ""
    repo_url: str | None = None
    demo_url: str | None = None
    tech: list[str] | None = None


class Projects:
    def __init__(self, projects: ProjectRepository, feedback: FeedbackRepository, uow: UnitOfWork, clock: Clock) -> None:
        self.projects, self.feedback, self.uow, self.clock = projects, feedback, uow, clock

    def _get(self, project_id: UUID) -> Project:
        p = self.projects.get(project_id)
        if p is None:
            raise NotFound("Projet introuvable.")
        return p

    def search(self, actor: Actor, *, search: str | None, tech: str | None, mine: bool, offset: int,
               limit: int) -> tuple[list[Project], int, set[UUID]]:
        items, total = self.projects.search(
            search=(search or "").strip()[:100] or None, tech=(tech or "").strip()[:30] or None,
            owner_id=actor.id if mine else None, include_hidden=actor.is_staff, viewer_id=actor.id,
            offset=max(offset, 0), limit=max(1, min(limit, 50)))
        return items, total, self.projects.starred_by(actor.id, [p.id for p in items])

    def get(self, actor: Actor, project_id: UUID) -> tuple[Project, list[Feedback], bool]:
        p = self._get(project_id)
        p.ensure_visible_to(actor)
        return p, self.feedback.for_project(p.id), bool(self.projects.starred_by(actor.id, [p.id]))

    def create(self, actor: Actor, data: ProjectInput) -> Project:
        now = self.clock.now()
        p = Project(id=new_id(), owner_id=actor.id, title="", summary="", created_at=now, updated_at=now)
        p.apply(title=data.title, summary=data.summary, description=data.description, repo_url=data.repo_url,
                demo_url=data.demo_url, tech=data.tech or [])
        with self.uow():
            self.projects.add(p)
        return p

    def update(self, actor: Actor, project_id: UUID, data: ProjectInput) -> Project:
        with self.uow():
            p = self._get(project_id)
            p.ensure_editable_by(actor)
            p.apply(title=data.title, summary=data.summary, description=data.description, repo_url=data.repo_url,
                    demo_url=data.demo_url, tech=data.tech or [])
            p.updated_at = self.clock.now()
            self.projects.save(p)
        return p

    def publish(self, actor: Actor, project_id: UUID, published: bool) -> Project:
        with self.uow():
            p = self._get(project_id)
            p.publish(actor, published)
            p.updated_at = self.clock.now()
            self.projects.save(p)
        return p

    def delete(self, actor: Actor, project_id: UUID) -> None:
        with self.uow():
            p = self._get(project_id)
            p.ensure_editable_by(actor)
            self.projects.delete(p.id)

    def set_hidden(self, actor: Actor, project_id: UUID, hidden: bool) -> Project:
        if not actor.is_staff:
            raise PermissionDenied()
        with self.uow():
            p = self._get(project_id)
            p.hidden = hidden
            self.projects.save(p)
        return p

    def star(self, actor: Actor, project_id: UUID) -> tuple[bool, int]:
        with self.uow():
            p = self._get(project_id)
            p.ensure_visible_to(actor)
            starred = self.projects.toggle_star(p.id, actor.id)
            return starred, self._get(p.id).star_count

    def add_feedback(self, actor: Actor, project_id: UUID, body: str) -> Feedback:
        with self.uow():
            p = self._get(project_id)
            p.ensure_visible_to(actor)
            p.ensure_accepts_feedback()
            fb = Feedback(id=new_id(), project_id=p.id, author_id=actor.id, body=Feedback.clean(body),
                          created_at=self.clock.now())
            self.feedback.add(fb)
        return fb

    def delete_feedback(self, actor: Actor, feedback_id: UUID) -> None:
        with self.uow():
            fb = self.feedback.get(feedback_id)
            if fb is None:
                raise NotFound("Retour introuvable.")
            if not (fb.author_id == actor.id or actor.is_admin):
                raise PermissionDenied()
            self.feedback.delete(fb.id)
