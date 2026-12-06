from collections import defaultdict
from uuid import UUID

from django.contrib.auth import get_user_model
from django.db.models import Count, Max, Q
from django.utils import timezone

from contexts.exercises.infrastructure import models as ex

from ..domain.model import Folder
from ..domain.ports import ExerciseRef, PersonRef, Stats, TeacherRow
from . import models as m


def _folder(row: m.Folder) -> Folder:
    return Folder(id=row.id, name=row.name, parent_id=row.parent_id, owner_id=row.owner_id, position=row.position,
                  created_at=row.created_at)


class DjangoFolderRepository:
    def all(self) -> list[Folder]:
        return [_folder(r) for r in m.Folder.objects.all()]

    def get(self, folder_id: UUID) -> Folder | None:
        row = m.Folder.objects.filter(pk=folder_id).first()
        return _folder(row) if row else None

    def add(self, folder: Folder) -> None:
        m.Folder.objects.create(id=folder.id, name=folder.name, parent_id=folder.parent_id, owner_id=folder.owner_id,
                                position=folder.position, created_at=folder.created_at or timezone.now())

    def save(self, folder: Folder) -> None:
        m.Folder.objects.filter(pk=folder.id).update(name=folder.name, parent_id=folder.parent_id, position=folder.position)

    def delete_and_reparent(self, folder_id: UUID, new_parent: UUID | None) -> int:
        m.Folder.objects.filter(parent_id=folder_id).update(parent_id=new_parent)
        placements = m.ExercisePlacement.objects.filter(folder_id=folder_id)
        moved = placements.count()
        if new_parent is None:
            placements.delete()
        else:
            placements.update(folder_id=new_parent)
        m.Folder.objects.filter(pk=folder_id).delete()
        return moved


class DjangoExerciseDirectory:
    """Lecture du contexte Exercises (anti-corruption) + rangement dans les dossiers."""

    def _ref(self, row: ex.Exercise, folders: dict[UUID, UUID]) -> ExerciseRef:
        return ExerciseRef(id=row.id, title=row.title, difficulty=row.difficulty, status=row.status,
                           is_active=row.is_active, max_attempts=row.max_attempts, author_id=row.author_id,
                           folder_id=folders.get(row.id))

    def exercises(self, *, for_students: bool, author_id: UUID | None = None) -> list[ExerciseRef]:
        qs = ex.Exercise.objects.order_by("title")
        if for_students:
            qs = qs.exclude(status="draft")
        if author_id is not None:
            qs = qs.filter(author_id=author_id)
        rows = list(qs)
        folders = dict(m.ExercisePlacement.objects.filter(exercise_id__in=[r.id for r in rows])
                       .values_list("exercise_id", "folder_id"))
        return [self._ref(r, folders) for r in rows]

    def get(self, exercise_id: UUID) -> ExerciseRef | None:
        row = ex.Exercise.objects.filter(pk=exercise_id).first()
        if row is None:
            return None
        folders = dict(m.ExercisePlacement.objects.filter(exercise_id=row.id).values_list("exercise_id", "folder_id"))
        return self._ref(row, folders)

    def place(self, exercise_id: UUID, folder_id: UUID | None) -> None:
        if folder_id is None:
            m.ExercisePlacement.objects.filter(exercise_id=exercise_id).delete()
        else:
            m.ExercisePlacement.objects.update_or_create(exercise_id=exercise_id, defaults={"folder_id": folder_id})


def _person(u: object) -> PersonRef:
    return PersonRef(id=u.id, full_name=u.full_name, email=u.email, role=u.role, status=u.status,  # type: ignore[attr-defined]
                     group_name=u.group_name, created_at=u.created_at,  # type: ignore[attr-defined]
                     last_activity_at=u.last_activity_at)  # type: ignore[attr-defined]


class DjangoProgressReader:
    def stats(self, exercise_ids: set[UUID], student_ids: set[UUID] | None = None) -> dict[tuple[UUID, UUID], Stats]:
        subs = ex.Submission.objects.filter(exercise_id__in=exercise_ids)
        wss = ex.Workspace.objects.filter(exercise_id__in=exercise_ids)
        if student_ids is not None:
            subs, wss = subs.filter(student_id__in=student_ids), wss.filter(student_id__in=student_ids)
        best = {(r["student_id"], r["exercise_id"]): r for r in subs.values("student_id", "exercise_id")
                .annotate(best=Max("score"), n=Count("id"), last=Max("created_at"))}
        work = {(w.student_id, w.exercise_id): w for w in wss.only(
            "student_id", "exercise_id", "time_spent_seconds", "edited_at", "runs_count", "started_at")}
        out: dict[tuple[UUID, UUID], Stats] = {}
        for key in set(best) | set(work):
            b, w = best.get(key), work.get(key)
            out[key] = Stats(
                best_score=b["best"] if b else None, attempts=b["n"] if b else 0,
                started=bool(w and (w.edited_at or w.runs_count or w.started_at)),
                time_spent_seconds=w.time_spent_seconds if w else 0, last_submission_at=b["last"] if b else None,
            )
        return out

    def people(self, *, role: str, ids: set[UUID] | None = None) -> list[PersonRef]:
        qs = get_user_model().objects.filter(role=role).order_by("full_name")
        if ids is not None:
            qs = qs.filter(pk__in=ids)
        return [_person(u) for u in qs]

    def students_of_author(self, author_id: UUID) -> set[UUID]:
        mine = ex.Exercise.objects.filter(author_id=author_id).values("id")
        return (set(ex.Submission.objects.filter(exercise_id__in=mine).values_list("student_id", flat=True))
                | set(ex.Workspace.objects.filter(exercise_id__in=mine).values_list("student_id", flat=True)))

    def teachers(self) -> list[TeacherRow]:
        users = get_user_model().objects.filter(Q(role="mentor") | Q(authored_exercises__isnull=False)).distinct()
        by_author: defaultdict[UUID, list[ex.Exercise]] = defaultdict(list)
        for e in ex.Exercise.objects.only("author_id", "status"):
            by_author[e.author_id].append(e)
        scores: defaultdict[UUID, list[int]] = defaultdict(list)
        reached: defaultdict[UUID, set[UUID]] = defaultdict(set)
        for author, sid, score in ex.Submission.objects.values_list("exercise__author_id", "student_id", "score"):
            scores[author].append(score)
            reached[author].add(sid)
        rows = []
        for u in users.order_by("full_name"):
            exs = by_author.get(u.id, [])
            sc = scores.get(u.id, [])
            rows.append(TeacherRow(
                person=_person(u), exercises_total=len(exs),
                published=sum(1 for e in exs if e.status == "published"),
                drafts=sum(1 for e in exs if e.status == "draft"),
                archived=sum(1 for e in exs if e.status == "archived"),
                submissions_received=len(sc), students_reached=len(reached.get(u.id, set())),
                average_score=round(sum(sc) / len(sc), 1) if sc else None,
            ))
        return rows
