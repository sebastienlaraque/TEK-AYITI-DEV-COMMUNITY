from dataclasses import dataclass
from datetime import datetime
from typing import Protocol
from uuid import UUID

from .model import Folder


@dataclass(frozen=True)
class ExerciseRef:
    """Vue d'un exercice du contexte Exercises, suffisante pour les parcours."""

    id: UUID
    title: str
    difficulty: str
    status: str
    is_active: bool
    max_attempts: int
    author_id: UUID
    folder_id: UUID | None


@dataclass(frozen=True)
class Stats:
    best_score: int | None
    attempts: int
    started: bool
    time_spent_seconds: int
    last_submission_at: datetime | None


@dataclass(frozen=True)
class PersonRef:
    id: UUID
    full_name: str
    email: str
    role: str
    status: str
    group_name: str
    created_at: datetime | None
    last_activity_at: datetime | None


@dataclass(frozen=True)
class TeacherRow:
    person: PersonRef
    exercises_total: int
    published: int
    drafts: int
    archived: int
    submissions_received: int
    students_reached: int
    average_score: float | None


class FolderRepository(Protocol):
    def all(self) -> list[Folder]: ...
    def get(self, folder_id: UUID) -> Folder | None: ...
    def add(self, folder: Folder) -> None: ...
    def save(self, folder: Folder) -> None: ...
    def delete_and_reparent(self, folder_id: UUID, new_parent: UUID | None) -> int:
        """Supprime le dossier ; sous-dossiers et exercices remontent dans new_parent. Renvoie les exercices déplacés."""
        ...


class ExerciseDirectory(Protocol):
    def exercises(self, *, for_students: bool, author_id: UUID | None = None) -> list[ExerciseRef]: ...
    def get(self, exercise_id: UUID) -> ExerciseRef | None: ...
    def place(self, exercise_id: UUID, folder_id: UUID | None) -> None: ...


class ProgressReader(Protocol):
    def stats(self, exercise_ids: set[UUID], student_ids: set[UUID] | None = None) -> dict[tuple[UUID, UUID], Stats]:
        """(étudiant, exercice) -> statistiques ; student_ids=None : tous les étudiants."""
        ...
    def people(self, *, role: str, ids: set[UUID] | None = None) -> list[PersonRef]: ...
    def students_of_author(self, author_id: UUID) -> set[UUID]: ...
    def teachers(self) -> list[TeacherRow]: ...
