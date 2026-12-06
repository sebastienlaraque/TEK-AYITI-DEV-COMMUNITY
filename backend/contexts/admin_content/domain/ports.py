from dataclasses import dataclass
from typing import Any, Protocol
from uuid import UUID

from .model import Dashboard, Report, ReportStatus, TargetType


@dataclass(frozen=True)
class AuditEntry:
    created_at: Any
    actor_email: str
    action: str
    target_type: str
    target_id: str
    detail: str


class ReportRepository(Protocol):
    def get(self, report_id: UUID) -> Report | None: ...
    def add(self, report: Report) -> None: ...
    def save(self, report: Report) -> None: ...
    def list(self, status: ReportStatus | None) -> list[Report]: ...
    def open_for(self, target_type: TargetType, target_id: UUID, reporter_id: UUID) -> bool: ...
    def resolve_all_for(self, report: Report) -> None:
        """Applique la décision aux autres signalements ouverts du même contenu."""
        ...


class ContentGateway(Protocol):
    """Accès aux contenus signalés des contextes Community et Projects."""

    def preview(self, target_type: TargetType, target_id: UUID) -> dict[str, Any] | None: ...
    def hide(self, target_type: TargetType, target_id: UUID) -> None: ...


class PlatformReader(Protocol):
    def dashboard(self) -> Dashboard: ...
    def audit(self, *, action: str | None, offset: int, limit: int) -> tuple[list[AuditEntry], int]: ...


class Settings(Protocol):
    def registration_requires_approval(self) -> bool: ...
    def set_registration_requires_approval(self, value: bool) -> None: ...


class AuditTrail(Protocol):
    def record(self, actor_id: UUID, action: str, *, target_type: str = "", target_id: Any = "", detail: str = "") -> None: ...


class ExerciseFactory(Protocol):
    """Création des exercices importés (contextes Exercises et Learning)."""

    def ensure_folder(self, actor_id: UUID, name: str, parent_id: UUID | None) -> UUID: ...
    def create(self, actor_id: UUID, role: str, data: dict[str, Any], tests: list[dict[str, Any]],
               folder_id: UUID | None) -> UUID: ...
    def verify_and_publish(self, actor_id: UUID, role: str, exercise_id: UUID, has_solution: bool) -> tuple[str, int | None]: ...
