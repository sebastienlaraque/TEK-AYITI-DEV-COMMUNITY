"""Projets : les étudiants présentent leurs réalisations ; la communauté et les professeurs donnent un retour."""

import re
from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum
from uuid import UUID

from shared.domain.actor import Actor
from shared.domain.errors import Conflict, NotFound, PermissionDenied, ValidationError

_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_URL = re.compile(r"^https?://[A-Za-z0-9.-]+(:\d{1,5})?(/[^\s<>\"]*)?$")
MAX_TECH = 8


class ProjectStatus(StrEnum):
    DRAFT = "draft"
    PUBLISHED = "published"


def _text(value: str, name: str, lo: int, hi: int) -> str:
    value = _CONTROL.sub("", value or "").strip()
    if not lo <= len(value) <= hi:
        raise ValidationError(f"« {name} » doit contenir entre {lo} et {hi} caractères.", details={name: ["length"]})
    return value


def clean_url(value: str | None, name: str) -> str:
    """Lien http(s) uniquement : jamais de javascript:, data:, etc."""
    value = (value or "").strip()
    if not value:
        return ""
    if len(value) > 300 or not _URL.match(value):
        raise ValidationError("Lien invalide : utilisez une adresse http(s)://…", details={name: ["invalid_url"]})
    return value


def clean_tech(items: list[str]) -> list[str]:
    out: list[str] = []
    for t in items or []:
        t = re.sub(r"[^\w+#.\- ]", "", t).strip()[:30]
        if t and t.lower() not in (o.lower() for o in out):
            out.append(t)
    if len(out) > MAX_TECH:
        raise ValidationError(f"{MAX_TECH} technologies maximum.", details={"tech": ["too_many"]})
    return out


@dataclass
class Project:
    id: UUID
    owner_id: UUID
    title: str
    summary: str
    description: str = ""
    repo_url: str = ""
    demo_url: str = ""
    tech: list[str] = field(default_factory=list)
    status: ProjectStatus = ProjectStatus.DRAFT
    hidden: bool = False
    created_at: datetime | None = None
    updated_at: datetime | None = None
    star_count: int = 0
    feedback_count: int = 0

    def apply(self, *, title: str, summary: str, description: str, repo_url: str | None, demo_url: str | None,
              tech: list[str]) -> None:
        self.title = _text(title, "title", 3, 120)
        self.summary = _text(summary, "summary", 10, 300)
        self.description = _CONTROL.sub("", description or "").strip()[:10_000]
        self.repo_url = clean_url(repo_url, "repo_url")
        self.demo_url = clean_url(demo_url, "demo_url")
        self.tech = clean_tech(tech)

    def is_owner(self, actor: Actor) -> bool:
        return actor.id == self.owner_id

    def visible_to(self, actor: Actor) -> bool:
        if self.is_owner(actor) or actor.is_staff:
            return True
        return self.status is ProjectStatus.PUBLISHED and not self.hidden

    def ensure_visible_to(self, actor: Actor) -> None:
        if not self.visible_to(actor):
            raise NotFound("Projet introuvable.")

    def ensure_editable_by(self, actor: Actor) -> None:
        if not (self.is_owner(actor) or actor.is_admin):
            raise PermissionDenied("Seul l'auteur du projet (ou un administrateur) peut le modifier.")

    def publish(self, actor: Actor, published: bool) -> None:
        self.ensure_editable_by(actor)
        self.status = ProjectStatus.PUBLISHED if published else ProjectStatus.DRAFT

    def ensure_accepts_feedback(self) -> None:
        if self.status is not ProjectStatus.PUBLISHED or self.hidden:
            raise Conflict("Les retours sont possibles uniquement sur un projet publié.")


@dataclass
class Feedback:
    id: UUID
    project_id: UUID
    author_id: UUID
    body: str
    created_at: datetime | None = None

    @staticmethod
    def clean(body: str) -> str:
        return _text(body, "body", 1, 3000)
