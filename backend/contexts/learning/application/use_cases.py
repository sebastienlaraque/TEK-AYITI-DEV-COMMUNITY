"""Use cases Learning : parcours (dossiers), progression, palmarès, suivi des étudiants et des professeurs."""

from dataclasses import dataclass, field
from datetime import datetime
from uuid import UUID

from shared.application.ports import Clock, UnitOfWork
from shared.domain.actor import Actor
from shared.domain.errors import NotFound, PermissionDenied, ValidationError
from shared.domain.ids import new_id

from ..domain.model import (
    ExerciseProgress,
    Folder,
    FolderTree,
    LeaderboardRow,
    ProgressSummary,
    clean_name,
    folder_counts,
    rank,
    summarize,
)
from ..domain.ports import ExerciseDirectory, ExerciseRef, FolderRepository, PersonRef, ProgressReader, Stats, TeacherRow

UNSET = object()
_EMPTY = Stats(best_score=None, attempts=0, started=False, time_spent_seconds=0, last_submission_at=None)


def _require_staff(actor: Actor) -> None:
    if not actor.is_staff:
        raise PermissionDenied()


def _progress(ex: ExerciseRef, s: Stats) -> ExerciseProgress:
    return ExerciseProgress(
        exercise_id=ex.id, title=ex.title, difficulty=ex.difficulty, status=ex.status, is_active=ex.is_active,
        max_attempts=ex.max_attempts, folder_id=ex.folder_id, best_score=s.best_score, attempts=s.attempts,
        started=s.started, time_spent_seconds=s.time_spent_seconds, last_submission_at=s.last_submission_at,
    )


@dataclass
class TreeView:
    folders: list[Folder]
    exercises: list[ExerciseProgress]
    counts: dict[UUID, tuple[int, int]]
    editable: set[UUID] = field(default_factory=set)


@dataclass
class StudentOverview:
    person: PersonRef
    summary: ProgressSummary
    last_submission_at: datetime | None = None


class Learning:
    def __init__(self, folders: FolderRepository, directory: ExerciseDirectory, progress: ProgressReader,
                 uow: UnitOfWork, clock: Clock) -> None:
        self.folders, self.directory, self.progress, self.uow, self.clock = folders, directory, progress, uow, clock

    # ------------------------------------------------------------ arborescence
    def tree(self, actor: Actor) -> TreeView:
        folders = self.folders.all()
        exercises = self.directory.exercises(for_students=actor.is_student)
        stats = self.progress.stats({e.id for e in exercises}, {actor.id}) if actor.is_student else {}
        items = [_progress(e, stats.get((actor.id, e.id), _EMPTY)) for e in exercises]
        tree = FolderTree(folders)
        return TreeView(folders=sorted(folders, key=lambda f: (f.position, f.name.lower())), exercises=items,
                        counts=folder_counts(tree, items), editable={f.id for f in folders if f.can_be_edited_by(actor)})

    def create_folder(self, actor: Actor, name: str, parent_id: UUID | None) -> Folder:
        _require_staff(actor)
        with self.uow():
            FolderTree(self.folders.all()).ensure_valid_parent(parent_id)
            folder = Folder(id=new_id(), name=clean_name(name), parent_id=parent_id, owner_id=actor.id,
                            created_at=self.clock.now())
            self.folders.add(folder)
        return folder

    def update_folder(self, actor: Actor, folder_id: UUID, *, name: str | None = None,
                      parent_id: object = UNSET, position: int | None = None) -> Folder:
        _require_staff(actor)
        with self.uow():
            folder = self._folder(folder_id)
            folder.ensure_editable_by(actor)
            if name is not None:
                folder.name = clean_name(name)
            if parent_id is not UNSET:
                if parent_id is not None and not isinstance(parent_id, UUID):
                    raise ValidationError("Dossier parent invalide.")
                FolderTree(self.folders.all()).ensure_valid_parent(parent_id, moving_id=folder.id)
                folder.parent_id = parent_id
            if position is not None:
                folder.position = max(0, min(position, 10_000))
            self.folders.save(folder)
        return folder

    def delete_folder(self, actor: Actor, folder_id: UUID) -> int:
        _require_staff(actor)
        with self.uow():
            folder = self._folder(folder_id)
            folder.ensure_editable_by(actor)
            return self.folders.delete_and_reparent(folder.id, folder.parent_id)  # rien n'est perdu

    def place_exercise(self, actor: Actor, exercise_id: UUID, folder_id: UUID | None) -> None:
        _require_staff(actor)
        with self.uow():
            ex = self.directory.get(exercise_id)
            if ex is None:
                raise NotFound("Exercice introuvable.")
            if not (actor.is_admin or ex.author_id == actor.id):
                raise PermissionDenied("Seul l'auteur de l'exercice ou un administrateur peut le ranger.")
            if folder_id is not None:
                self._folder(folder_id)
            self.directory.place(exercise_id, folder_id)

    def _folder(self, folder_id: UUID) -> Folder:
        folder = self.folders.get(folder_id)
        if folder is None:
            raise NotFound("Dossier introuvable.")
        return folder

    # ------------------------------------------------------------ progression
    def my_progress(self, actor: Actor) -> tuple[ProgressSummary, list[ExerciseProgress]]:
        if not actor.is_student:
            raise PermissionDenied("Réservé aux étudiants.")
        exercises = self.directory.exercises(for_students=True)
        stats = self.progress.stats({e.id for e in exercises}, {actor.id})
        items = [_progress(e, stats.get((actor.id, e.id), _EMPTY)) for e in exercises]
        return summarize(items), items

    def leaderboard(self, actor: Actor, limit: int = 50) -> tuple[list[LeaderboardRow], LeaderboardRow | None]:
        exercises = self.directory.exercises(for_students=True)
        stats = self.progress.stats({e.id for e in exercises})
        people = {p.id: p for p in self.progress.people(role="student") if p.status == "active"}
        acc: dict[UUID, list[Stats]] = {}
        for (sid, _eid), s in stats.items():
            if sid in people and s.best_score is not None:
                acc.setdefault(sid, []).append(s)
        rows = rank([
            LeaderboardRow(student_id=sid, full_name=people[sid].full_name, group_name=people[sid].group_name,
                           points=sum(s.best_score or 0 for s in ss), done=sum(1 for s in ss if s.best_score == 100),
                           attempted=len(ss), last_submission_at=max((s.last_submission_at for s in ss
                                                                      if s.last_submission_at), default=None))
            for sid, ss in acc.items()
        ])
        me = next((r for r in rows if r.student_id == actor.id), None)
        return rows[:max(1, min(limit, 200))], me

    # ------------------------------------------------------------ suivi (professeurs et administrateurs)
    def _scope(self, actor: Actor) -> tuple[list[ExerciseRef], set[UUID] | None]:
        _require_staff(actor)
        if actor.is_admin:
            return self.directory.exercises(for_students=False), None
        return self.directory.exercises(for_students=False, author_id=actor.id), self.progress.students_of_author(actor.id)

    def students(self, actor: Actor) -> list[StudentOverview]:
        exercises, ids = self._scope(actor)
        visible = [e for e in exercises if e.status != "draft"] if actor.is_admin else exercises
        people = self.progress.people(role="student", ids=ids)
        stats = self.progress.stats({e.id for e in visible}, {p.id for p in people})
        out = []
        for p in people:
            items = [_progress(e, stats.get((p.id, e.id), _EMPTY)) for e in visible]
            last = max((i.last_submission_at for i in items if i.last_submission_at), default=None)
            out.append(StudentOverview(person=p, summary=summarize(items), last_submission_at=last))
        return out

    def student_detail(self, actor: Actor, student_id: UUID) -> tuple[PersonRef, list[ExerciseProgress]]:
        exercises, ids = self._scope(actor)
        if ids is not None and student_id not in ids:
            raise NotFound("Étudiant introuvable.")
        people = self.progress.people(role="student", ids={student_id})
        if not people:
            raise NotFound("Étudiant introuvable.")
        stats = self.progress.stats({e.id for e in exercises}, {student_id})
        items = [_progress(e, stats.get((student_id, e.id), _EMPTY)) for e in exercises]
        return people[0], [i for i in items if i.status != "draft" or i.attempts or i.started]

    def teachers(self, actor: Actor) -> list[TeacherRow]:
        if not actor.is_admin:
            raise PermissionDenied()
        return self.progress.teachers()
