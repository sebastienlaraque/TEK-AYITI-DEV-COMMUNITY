from typing import Any
from uuid import UUID

from django.contrib.auth import get_user_model
from django.db.models import Q
from django.utils import timezone

from contexts.exercises.infrastructure import models as ex

from ..domain.model import ExerciseInfo, Message, Reply, Topic
from ..domain.ports import Author
from . import models as m


class DjangoExerciseLookup:
    def get(self, exercise_id: UUID) -> ExerciseInfo | None:
        row = ex.Exercise.objects.filter(pk=exercise_id).only("title", "author_id", "status").first()
        return ExerciseInfo(id=row.id, title=row.title, author_id=row.author_id, status=row.status) if row else None

    def titles(self, ids: set[UUID]) -> dict[UUID, str]:
        return dict(ex.Exercise.objects.filter(pk__in=ids).values_list("id", "title"))


class DjangoPeople:
    def authors(self, ids: set[UUID]) -> dict[UUID, Author]:
        rows = get_user_model().objects.filter(pk__in=ids).values_list("id", "full_name", "role", "avatar_version")
        return {i: Author(id=i, full_name=n, role=r, avatar_version=v) for i, n, r, v in rows}

    def is_student(self, user_id: UUID) -> bool:
        return get_user_model().objects.filter(pk=user_id, role="student").exists()


def _msg(r: m.Message) -> Message:
    return Message(id=r.id, exercise_id=r.exercise_id, student_id=r.student_id, author_id=r.author_id, content=r.content,
                   sent_at=r.sent_at, read_at=r.read_at)


class DjangoMessageRepository:
    def thread(self, exercise_id: UUID, student_id: UUID) -> list[Message]:
        return [_msg(r) for r in m.Message.objects.filter(exercise_id=exercise_id, student_id=student_id)]

    def add(self, message: Message) -> None:
        m.Message.objects.create(id=message.id, exercise_id=message.exercise_id, student_id=message.student_id,
                                 author_id=message.author_id, content=message.content, sent_at=message.sent_at)

    def mark_read(self, ids: list[UUID], when: Any) -> None:
        m.Message.objects.filter(pk__in=ids, read_at__isnull=True).update(read_at=when)

    def visible_to(self, *, student_id: UUID | None, author_id: UUID | None) -> list[Message]:
        qs = m.Message.objects.all()
        if student_id is not None:
            qs = qs.filter(student_id=student_id)
        if author_id is not None:
            qs = qs.filter(exercise__author_id=author_id)
        return [_msg(r) for r in qs]


_TOPIC = ("title", "body", "tags", "exercise_id", "created_at", "updated_at", "last_activity_at", "pinned", "locked",
          "hidden", "solution_id", "reply_count")


def _topic(r: m.Topic) -> Topic:
    return Topic(id=r.id, author_id=r.author_id, **{f: getattr(r, f) for f in _TOPIC})


class DjangoTopicRepository:
    def get(self, topic_id: UUID) -> Topic | None:
        r = m.Topic.objects.filter(pk=topic_id).first()
        return _topic(r) if r else None

    def add(self, t: Topic) -> None:
        m.Topic.objects.create(id=t.id, author_id=t.author_id, **{f: getattr(t, f) for f in _TOPIC})

    def save(self, t: Topic) -> None:
        m.Topic.objects.filter(pk=t.id).update(**{f: getattr(t, f) for f in _TOPIC})

    def delete(self, topic_id: UUID) -> None:
        m.Topic.objects.filter(pk=topic_id).update(solution=None)
        m.Topic.objects.filter(pk=topic_id).delete()

    def search(self, *, search: str | None, tag: str | None, include_hidden: bool, viewer_id: UUID,
               offset: int, limit: int) -> tuple[list[Topic], int]:
        qs = m.Topic.objects.all()
        if not include_hidden:
            qs = qs.filter(Q(hidden=False) | Q(author_id=viewer_id))
        if search:
            qs = qs.filter(Q(title__icontains=search) | Q(body__icontains=search))
        if tag:
            qs = qs.filter(tags__contains=[tag])
        return [_topic(r) for r in qs[offset:offset + limit]], qs.count()


def _reply(r: m.Reply) -> Reply:
    return Reply(id=r.id, topic_id=r.topic_id, author_id=r.author_id, body=r.body, created_at=r.created_at,
                 updated_at=r.updated_at, hidden=r.hidden)


class DjangoReplyRepository:
    def get(self, reply_id: UUID) -> Reply | None:
        r = m.Reply.objects.filter(pk=reply_id).first()
        return _reply(r) if r else None

    def for_topic(self, topic_id: UUID) -> list[Reply]:
        return [_reply(r) for r in m.Reply.objects.filter(topic_id=topic_id)]

    def add(self, r: Reply) -> None:
        m.Reply.objects.create(id=r.id, topic_id=r.topic_id, author_id=r.author_id, body=r.body, hidden=r.hidden,
                               created_at=r.created_at or timezone.now(), updated_at=r.updated_at or timezone.now())

    def save(self, r: Reply) -> None:
        m.Reply.objects.filter(pk=r.id).update(body=r.body, hidden=r.hidden, updated_at=r.updated_at)

    def delete(self, reply_id: UUID) -> None:
        m.Reply.objects.filter(pk=reply_id).delete()


