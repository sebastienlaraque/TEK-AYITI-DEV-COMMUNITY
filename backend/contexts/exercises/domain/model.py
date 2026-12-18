"""Domaine Exercises (pur Python). Règles reprises de l'ancien projet tek-ayiti."""

import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import StrEnum
from uuid import UUID

from shared.domain.errors import Conflict, PermissionDenied, ValidationError

FILENAME_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*\.py$")
MAX_CODE_CHARS = 100_000


class Difficulty(StrEnum):
    EASY = "easy"
    MEDIUM = "medium"
    HARD = "hard"


class ExerciseStatus(StrEnum):
    DRAFT = "draft"
    PUBLISHED = "published"
    ARCHIVED = "archived"


class Visibility(StrEnum):
    PUBLIC = "public"
    HIDDEN = "hidden"


class Verification(StrEnum):
    SERVER = "server_verified"
    CLIENT = "client_reported"


@dataclass(frozen=True)
class Actor:
    id: UUID
    role: str

    @property
    def is_admin(self) -> bool:
        return self.role == "admin"

    @property
    def is_staff(self) -> bool:
        return self.role in ("mentor", "admin")


class AttemptsExhausted(Conflict):
    code = "attempts_exhausted"
    default_message = "Vous avez utilisé toutes vos tentatives pour cet exercice."


class WorkspaceLocked(Conflict):
    code = "workspace_locked"
    default_message = ("Votre solution est soumise : elle ne peut plus être modifiée "
                       "(votre mentor peut autoriser une nouvelle tentative).")


class TimeIsUp(Conflict):
    code = "time_is_up"
    default_message = ("Le temps est écoulé : votre dernier brouillon enregistré a été soumis automatiquement "
                       "(votre mentor peut autoriser une nouvelle tentative).")


# Marge pour la latence du réseau : une soumission envoyée à la dernière seconde arrive quand même.
TIME_GRACE_SECONDS = 60


class SubmissionsClosed(Conflict):
    code = "submissions_closed"
    default_message = "Les soumissions sont fermées pour cet exercice."


class NoTests(Conflict):
    code = "no_tests"
    default_message = "Cet exercice n'a pas encore de tests."


class StaleVersion(Conflict):
    code = "stale_version"
    default_message = "L'exercice a été modifié entre-temps : rechargez la page."


def same_code(a: str, b: str) -> bool:
    """Même code, aux espaces de fin de ligne et lignes vides de début/fin près (fins de ligne Windows comprises)."""
    def norm(code: str) -> str:
        return "\n".join(line.rstrip() for line in code.strip().splitlines())
    return norm(a) == norm(b)


def _check_code(code: str, field_name: str) -> None:
    if len(code) > MAX_CODE_CHARS:
        raise ValidationError("Code trop long (100 000 caractères maximum).", details={field_name: ["too_long"]})


@dataclass
class TestFile:
    __test__ = False  # pas une classe de test pytest

    id: UUID
    exercise_id: UUID
    name: str
    content: str
    visibility: Visibility = Visibility.PUBLIC
    weight: int = 1
    teacher_message: str = ""

    def __post_init__(self) -> None:
        self.name = self.name.strip()
        if not 1 <= len(self.name) <= 100:
            raise ValidationError("Le nom du fichier de test doit contenir 1 à 100 caractères.", details={"name": ["length"]})
        if not 1 <= self.weight <= 100:
            raise ValidationError("Le poids doit être compris entre 1 et 100.", details={"weight": ["range"]})
        if not self.content.strip():
            raise ValidationError("Le fichier de test est vide.", details={"content": ["required"]})
        _check_code(self.content, "content")
        if len(self.teacher_message) > 500:
            raise ValidationError("Message limité à 500 caractères.", details={"teacher_message": ["length"]})


@dataclass
class Exercise:
    id: UUID
    author_id: UUID
    title: str
    student_filename: str
    short_description: str = ""
    instructions: str = ""
    difficulty: Difficulty = Difficulty.EASY
    starter_code: str = ""
    solution_code: str = ""
    max_attempts: int = 3
    status: ExerciseStatus = ExerciseStatus.DRAFT
    is_active: bool = True
    time_limit_minutes: int | None = None
    hints: list[str] = field(default_factory=list)
    version: int = 1
    created_at: datetime | None = None
    updated_at: datetime | None = None

    def __post_init__(self) -> None:
        self.validate()

    def validate(self) -> None:
        self.title = self.title.strip()
        errors: dict[str, list[str]] = {}
        if not 3 <= len(self.title) <= 200:
            errors["title"] = ["Le titre doit contenir 3 à 200 caractères."]
        if not FILENAME_RE.match(self.student_filename) or len(self.student_filename) > 100:
            errors["student_filename"] = ["Nom de fichier Python invalide (ex. calculatrice.py)."]
        if len(self.short_description) > 300:
            errors["short_description"] = ["300 caractères maximum."]
        if not 1 <= self.max_attempts <= 100:
            errors["max_attempts"] = ["Entre 1 et 100 tentatives."]
        if self.time_limit_minutes is not None and not 1 <= self.time_limit_minutes <= 600:
            errors["time_limit_minutes"] = ["Entre 1 et 600 minutes."]
        if len(self.hints) > 10 or any(len(h) > 500 for h in self.hints):
            errors["hints"] = ["10 indices maximum, 500 caractères chacun."]
        if errors:
            raise ValidationError(next(iter(errors.values()))[0], details=errors)
        _check_code(self.starter_code, "starter_code")
        _check_code(self.solution_code, "solution_code")

    def can_be_managed_by(self, actor: Actor) -> bool:
        """Seuls l'auteur (mentor) ou un administrateur modifient un exercice."""
        return actor.is_admin or (actor.role == "mentor" and actor.id == self.author_id)

    def ensure_managed_by(self, actor: Actor) -> None:
        if not self.can_be_managed_by(actor):
            raise PermissionDenied("Cet exercice appartient à un collègue : vous pouvez le consulter, pas le modifier.")

    @property
    def visible_to_students(self) -> bool:
        return self.status is not ExerciseStatus.DRAFT

    def ensure_accepts_submissions(self) -> None:
        if self.status is not ExerciseStatus.PUBLISHED:
            raise SubmissionsClosed()
        if not self.is_active:
            raise SubmissionsClosed("Cet exercice est inactif : les soumissions sont fermées pour le moment.")

    def change_status(self, status: ExerciseStatus, test_count: int) -> None:
        if status is ExerciseStatus.PUBLISHED and test_count == 0:
            raise NoTests("Ajoutez au moins un fichier de test avant de publier.")
        self.status = status


@dataclass
class Workspace:
    """Brouillon et état de travail d'un étudiant sur un exercice (horodaté par le serveur)."""

    student_id: UUID
    exercise_id: UUID
    code: str
    time_spent_seconds: int = 0
    started_at: datetime | None = None
    edited_at: datetime | None = None  # dernière écriture RÉELLE (ouvrir l'exercice n'est pas écrire)
    submitted_at: datetime | None = None
    final_seconds: int | None = None
    locked: bool = False
    extra_attempts: int = 0
    runs_count: int = 0
    last_run_at: datetime | None = None
    last_run_passed: int | None = None
    last_run_total: int | None = None
    last_run_status: str = ""
    updated_at: datetime | None = None

    def ensure_unlocked(self) -> None:
        if self.locked:
            raise WorkspaceLocked()

    def save_code(self, code: str, now: datetime) -> None:
        self.ensure_unlocked()
        _check_code(code, "code")
        self.code, self.edited_at = code, now
        self.started_at = self.started_at or now

    def add_time(self, seconds: int, now: datetime, limit_minutes: int | None) -> bool:
        """Ajoute du temps passé (indicatif, envoyé par le navigateur) ; renvoie True si la limite est atteinte."""
        if self.locked:
            return False
        self.time_spent_seconds += max(0, min(seconds, 120))  # un appel couvre au plus 2 minutes
        self.started_at = self.started_at or now
        return self.time_is_up(now, limit_minutes)

    def start_clock(self, now: datetime) -> None:
        self.started_at = self.started_at or now

    def time_is_up(self, now: datetime, limit_minutes: int | None) -> bool:
        """La limite de temps se mesure en temps réel depuis l'ouverture de l'exercice, sur l'horloge du serveur :
        le chrono envoyé par le navigateur ne peut ni la retarder ni la contourner (revue du 2026-12-18)."""
        if not limit_minutes or self.started_at is None:
            return False
        return now >= self.started_at + timedelta(seconds=limit_minutes * 60 + TIME_GRACE_SECONDS)

    def record_run(self, passed: int, total: int, status: str, now: datetime, *, counts_as_run: bool = True) -> None:
        """Dernier résultat connu (suivi du mentor). Une soumission met à jour le résultat sans compter un « essai »."""
        if counts_as_run:
            self.runs_count += 1
        self.last_run_at, self.last_run_passed, self.last_run_total, self.last_run_status = now, passed, total, status[:30]

    def lock(self, now: datetime) -> None:
        self.locked, self.submitted_at = True, now
        self.started_at = self.started_at or now
        self.final_seconds = self.time_spent_seconds

    def reopen(self) -> None:
        self.locked, self.submitted_at, self.final_seconds = False, None, None
        self.extra_attempts += 1

    def attempts_allowed(self, exercise: Exercise) -> int:
        return exercise.max_attempts + self.extra_attempts


@dataclass
class Submission:
    id: UUID
    student_id: UUID
    exercise_id: UUID
    code: str
    score: int
    results: dict[str, object]
    verification: Verification = Verification.SERVER
    created_at: datetime | None = None
