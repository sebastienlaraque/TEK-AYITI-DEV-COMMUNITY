"""Parcours : dossiers d'exercices imbriqués (cours > chapitre > exercices) et progression des étudiants."""

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from uuid import UUID

from shared.domain.actor import Actor
from shared.domain.errors import PermissionDenied, ValidationError

MAX_DEPTH = 6
NAME_MAX = 100


def clean_name(name: str) -> str:
    name = " ".join((name or "").split())
    if not 1 <= len(name) <= NAME_MAX:
        raise ValidationError(f"Le nom du dossier doit contenir entre 1 et {NAME_MAX} caractères.",
                              details={"name": ["length"]})
    return name


@dataclass
class Folder:
    id: UUID
    name: str
    parent_id: UUID | None
    owner_id: UUID
    position: int = 0
    created_at: datetime | None = None

    def can_be_edited_by(self, actor: Actor) -> bool:
        return actor.is_admin or (actor.is_staff and actor.id == self.owner_id)

    def ensure_editable_by(self, actor: Actor) -> None:
        if not self.can_be_edited_by(actor):
            raise PermissionDenied("Seul le créateur du dossier ou un administrateur peut le modifier.")


class FolderTree:
    """Vue de l'arborescence complète : profondeur, cycles, descendants."""

    def __init__(self, folders: list[Folder]) -> None:
        self.by_id = {f.id: f for f in folders}

    def ancestors(self, folder_id: UUID | None) -> list[UUID]:
        out: list[UUID] = []
        while folder_id is not None and folder_id not in out:
            out.append(folder_id)
            parent = self.by_id.get(folder_id)
            folder_id = parent.parent_id if parent else None
        return out

    def ensure_valid_parent(self, parent_id: UUID | None, moving_id: UUID | None = None) -> None:
        if parent_id is None:
            return
        if parent_id not in self.by_id:
            raise ValidationError("Dossier parent introuvable.", details={"parent_id": ["not_found"]})
        chain = self.ancestors(parent_id)
        if moving_id is not None and moving_id in chain:
            raise ValidationError("Impossible de placer un dossier dans lui-même ou dans l'un de ses sous-dossiers.",
                                  details={"parent_id": ["cycle"]})
        depth_below = self.height(moving_id) if moving_id else 1
        if len(chain) + depth_below > MAX_DEPTH:
            raise ValidationError(f"Profondeur maximale atteinte ({MAX_DEPTH} niveaux de dossiers).",
                                  details={"parent_id": ["too_deep"]})

    def height(self, folder_id: UUID) -> int:
        """Nombre de niveaux du sous-arbre (1 pour un dossier sans sous-dossier)."""
        children = [f.id for f in self.by_id.values() if f.parent_id == folder_id]
        return 1 + max((self.height(c) for c in children), default=0)

    def descendants(self, folder_id: UUID) -> set[UUID]:
        out = {folder_id}
        changed = True
        while changed:
            changed = False
            for f in self.by_id.values():
                if f.parent_id in out and f.id not in out:
                    out.add(f.id)
                    changed = True
        return out


class ProgressState(StrEnum):
    TODO = "todo"
    IN_PROGRESS = "in_progress"
    DONE = "done"


@dataclass(frozen=True)
class ExerciseProgress:
    exercise_id: UUID
    title: str
    difficulty: str
    status: str
    is_active: bool
    max_attempts: int
    folder_id: UUID | None
    best_score: int | None = None
    attempts: int = 0
    started: bool = False
    time_spent_seconds: int = 0
    last_submission_at: datetime | None = None

    @property
    def state(self) -> ProgressState:
        if self.best_score == 100:
            return ProgressState.DONE
        if self.attempts or self.started:
            return ProgressState.IN_PROGRESS
        return ProgressState.TODO


@dataclass(frozen=True)
class ProgressSummary:
    total: int
    done: int
    in_progress: int
    points: int
    average_best: float | None
    time_spent_seconds: int

    @property
    def percent(self) -> int:
        return round(100 * self.done / self.total) if self.total else 0


def summarize(items: list[ExerciseProgress]) -> ProgressSummary:
    scored = [i.best_score for i in items if i.best_score is not None]
    return ProgressSummary(
        total=len(items),
        done=sum(1 for i in items if i.state is ProgressState.DONE),
        in_progress=sum(1 for i in items if i.state is ProgressState.IN_PROGRESS),
        points=sum(scored),
        average_best=round(sum(scored) / len(scored), 1) if scored else None,
        time_spent_seconds=sum(i.time_spent_seconds for i in items),
    )


def folder_counts(tree: FolderTree, items: list[ExerciseProgress]) -> dict[UUID, tuple[int, int]]:
    """Pour chaque dossier : (exercices réussis, exercices au total), sous-dossiers compris."""
    out: dict[UUID, tuple[int, int]] = {}
    for fid in tree.by_id:
        scope = tree.descendants(fid)
        inside = [i for i in items if i.folder_id in scope]
        out[fid] = (sum(1 for i in inside if i.state is ProgressState.DONE), len(inside))
    return out


@dataclass(frozen=True)
class LeaderboardRow:
    student_id: UUID
    full_name: str
    group_name: str
    points: int
    done: int
    attempted: int
    last_submission_at: datetime | None
    rank: int = 0


def rank(rows: list[LeaderboardRow]) -> list[LeaderboardRow]:
    """Classement : points, puis exercices réussis ; à égalité, même rang (1, 2, 2, 4)."""
    ordered = sorted(rows, key=lambda r: (-r.points, -r.done, r.full_name.lower()))
    out: list[LeaderboardRow] = []
    for i, r in enumerate(ordered):
        same = out and (out[-1].points, out[-1].done) == (r.points, r.done)
        out.append(LeaderboardRow(**{**r.__dict__, "rank": out[-1].rank if same else i + 1}))
    return out
