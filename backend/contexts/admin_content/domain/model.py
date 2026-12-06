"""Administration des contenus : signalements (modération), import d'exercices, tableau de bord."""

import re
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from uuid import UUID

from shared.domain.actor import Actor
from shared.domain.errors import Conflict, PermissionDenied, ValidationError

_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


class TargetType(StrEnum):
    TOPIC = "topic"
    REPLY = "reply"
    PROJECT = "project"
    FEEDBACK = "feedback"


class ReportStatus(StrEnum):
    OPEN = "open"
    RESOLVED = "resolved"  # contenu masqué
    DISMISSED = "dismissed"  # signalement rejeté


class Decision(StrEnum):
    HIDE = "hide"
    DISMISS = "dismiss"


@dataclass
class Report:
    id: UUID
    target_type: TargetType
    target_id: UUID
    reporter_id: UUID
    reason: str
    created_at: datetime
    status: ReportStatus = ReportStatus.OPEN
    resolved_by: UUID | None = None
    resolved_at: datetime | None = None
    note: str = ""

    @staticmethod
    def clean_reason(reason: str) -> str:
        reason = _CONTROL.sub("", reason or "").strip()
        if not 3 <= len(reason) <= 500:
            raise ValidationError("Expliquez le problème en 3 à 500 caractères.", details={"reason": ["length"]})
        return reason

    def resolve(self, actor: Actor, decision: Decision, when: datetime, note: str = "") -> None:
        if not actor.is_staff:
            raise PermissionDenied()
        if self.status is not ReportStatus.OPEN:
            raise Conflict("Ce signalement est déjà traité.")
        self.status = ReportStatus.RESOLVED if decision is Decision.HIDE else ReportStatus.DISMISSED
        self.resolved_by, self.resolved_at = actor.id, when
        self.note = _CONTROL.sub("", note or "").strip()[:500]


@dataclass(frozen=True)
class Dashboard:
    users_by_role: dict[str, int]
    users_by_status: dict[str, int]
    exercises_by_status: dict[str, int]
    submissions_total: int
    submissions_7d: int
    average_score_7d: float | None
    active_today: int
    online_now: int
    topics: int
    projects_published: int
    open_reports: int
    daily_submissions: list[tuple[str, int]]
