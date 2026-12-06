"""Use cases Community : discussions d'exercice (privées) et forum d'entraide."""

from dataclasses import dataclass
from uuid import UUID

from shared.application.ports import Clock, UnitOfWork
from shared.domain.actor import Actor
from shared.domain.errors import NotFound, PermissionDenied
from shared.domain.ids import new_id

from ..domain.model import (
    BODY_MAX,
    MESSAGE_MAX,
    TITLE_MAX,
    TITLE_MIN,
    ExerciseInfo,
    Message,
    Reply,
    Topic,
    clean_tags,
    clean_text,
    conversation_student,
    is_unread_for,
)
from ..domain.ports import ConversationRow, ExerciseLookup, MessageRepository, People, ReplyRepository, TopicRepository


class Conversations:
    def __init__(self, messages: MessageRepository, exercises: ExerciseLookup, people: People, uow: UnitOfWork,
                 clock: Clock) -> None:
        self.messages, self.exercises, self.people, self.uow, self.clock = messages, exercises, people, uow, clock

    def _exercise(self, exercise_id: UUID) -> ExerciseInfo:
        ex = self.exercises.get(exercise_id)
        if ex is None:
            raise NotFound("Exercice introuvable.")
        return ex

    def _student(self, actor: Actor, ex: ExerciseInfo, student_id: UUID | None) -> UUID:
        sid = conversation_student(actor, ex, student_id)
        if not actor.is_student and not self.people.is_student(sid):
            raise NotFound("Étudiant introuvable.")
        return sid

    def thread(self, actor: Actor, exercise_id: UUID, student_id: UUID | None) -> tuple[ExerciseInfo, UUID, list[Message]]:
        """Lit la conversation ; les messages de l'autre côté passent à « lu »."""
        with self.uow():
            ex = self._exercise(exercise_id)
            sid = self._student(actor, ex, student_id)
            msgs = self.messages.thread(ex.id, sid)
            unread = [m.id for m in msgs if is_unread_for(actor, m)]
            if unread:
                now = self.clock.now()
                self.messages.mark_read(unread, now)
                for m in msgs:
                    if m.id in unread:
                        m.read_at = now
        return ex, sid, msgs

    def send(self, actor: Actor, exercise_id: UUID, student_id: UUID | None, content: str) -> Message:
        with self.uow():
            ex = self._exercise(exercise_id)
            sid = self._student(actor, ex, student_id)
            msg = Message(id=new_id(), exercise_id=ex.id, student_id=sid, author_id=actor.id,
                          content=clean_text(content, field_name="content", max_len=MESSAGE_MAX), sent_at=self.clock.now())
            self.messages.add(msg)
        return msg

    def _visible(self, actor: Actor) -> list[Message]:
        if actor.is_student:
            return self.messages.visible_to(student_id=actor.id, author_id=None)
        if actor.is_admin:
            return self.messages.visible_to(student_id=None, author_id=None)
        if actor.is_staff:
            return self.messages.visible_to(student_id=None, author_id=actor.id)
        raise PermissionDenied()

    def inbox(self, actor: Actor) -> list[ConversationRow]:
        """Une ligne par (exercice, étudiant) : non lus d'abord, puis du plus récent au plus ancien."""
        convs: dict[tuple[UUID, UUID], tuple[Message, int]] = {}
        for m in sorted(self._visible(actor), key=lambda m: m.sent_at):
            _last, unread = convs.get((m.exercise_id, m.student_id), (m, 0))
            convs[(m.exercise_id, m.student_id)] = (m, unread + (1 if is_unread_for(actor, m) else 0))
        rows = [ConversationRow(exercise_id=e, student_id=s, last=last, unread=n) for (e, s), (last, n) in convs.items()]
        rows.sort(key=lambda r: r.last.sent_at, reverse=True)
        rows.sort(key=lambda r: r.unread == 0)
        return rows

    def unread_count(self, actor: Actor) -> int:
        return sum(1 for m in self._visible(actor) if is_unread_for(actor, m))


@dataclass
class TopicInput:
    title: str
    body: str
    tags: list[str]
    exercise_id: UUID | None = None


class Forum:
    def __init__(self, topics: TopicRepository, replies: ReplyRepository, uow: UnitOfWork, clock: Clock) -> None:
        self.topics, self.replies, self.uow, self.clock = topics, replies, uow, clock

    def _topic(self, topic_id: UUID) -> Topic:
        t = self.topics.get(topic_id)
        if t is None:
            raise NotFound("Sujet introuvable.")
        return t

    def _reply(self, reply_id: UUID) -> Reply:
        r = self.replies.get(reply_id)
        if r is None:
            raise NotFound("Réponse introuvable.")
        return r

    def search(self, actor: Actor, *, search: str | None, tag: str | None, offset: int, limit: int) -> tuple[list[Topic], int]:
        return self.topics.search(search=(search or "").strip()[:100] or None, tag=(tag or "").strip().lower() or None,
                                  include_hidden=actor.is_staff, viewer_id=actor.id, offset=max(offset, 0),
                                  limit=max(1, min(limit, 50)))

    def get(self, actor: Actor, topic_id: UUID) -> tuple[Topic, list[Reply]]:
        t = self._topic(topic_id)
        t.ensure_visible_to(actor)
        replies = [r for r in self.replies.for_topic(t.id) if not r.hidden or actor.is_staff or r.author_id == actor.id]
        return t, replies

    def create(self, actor: Actor, data: TopicInput) -> Topic:
        now = self.clock.now()
        t = Topic(id=new_id(), author_id=actor.id,
                  title=clean_text(data.title, field_name="title", max_len=TITLE_MAX, min_len=TITLE_MIN),
                  body=clean_text(data.body, field_name="body", max_len=BODY_MAX), tags=clean_tags(data.tags),
                  exercise_id=data.exercise_id, created_at=now, updated_at=now, last_activity_at=now)
        with self.uow():
            self.topics.add(t)
        return t

    def update(self, actor: Actor, topic_id: UUID, data: TopicInput) -> Topic:
        with self.uow():
            t = self._topic(topic_id)
            t.ensure_editable_by(actor)
            t.title = clean_text(data.title, field_name="title", max_len=TITLE_MAX, min_len=TITLE_MIN)
            t.body = clean_text(data.body, field_name="body", max_len=BODY_MAX)
            t.tags = clean_tags(data.tags)
            t.updated_at = self.clock.now()
            self.topics.save(t)
        return t

    def delete(self, actor: Actor, topic_id: UUID) -> None:
        with self.uow():
            t = self._topic(topic_id)
            t.ensure_editable_by(actor)
            self.topics.delete(t.id)

    def moderate(self, actor: Actor, topic_id: UUID, *, pinned: bool | None = None, locked: bool | None = None,
                 hidden: bool | None = None) -> Topic:
        if not actor.is_staff:
            raise PermissionDenied()
        with self.uow():
            t = self._topic(topic_id)
            t.pinned = t.pinned if pinned is None else pinned
            t.locked = t.locked if locked is None else locked
            t.hidden = t.hidden if hidden is None else hidden
            self.topics.save(t)
        return t

    def reply(self, actor: Actor, topic_id: UUID, body: str) -> Reply:
        with self.uow():
            t = self._topic(topic_id)
            t.ensure_visible_to(actor)
            t.ensure_accepts_replies(actor)
            now = self.clock.now()
            r = Reply(id=new_id(), topic_id=t.id, author_id=actor.id,
                      body=clean_text(body, field_name="body", max_len=BODY_MAX), created_at=now, updated_at=now)
            self.replies.add(r)
            t.last_activity_at, t.reply_count = now, t.reply_count + 1
            self.topics.save(t)
        return r

    def edit_reply(self, actor: Actor, reply_id: UUID, body: str) -> Reply:
        with self.uow():
            r = self._reply(reply_id)
            r.ensure_editable_by(actor)
            r.body, r.updated_at = clean_text(body, field_name="body", max_len=BODY_MAX), self.clock.now()
            self.replies.save(r)
        return r

    def delete_reply(self, actor: Actor, reply_id: UUID) -> None:
        with self.uow():
            r = self._reply(reply_id)
            r.ensure_editable_by(actor)
            t = self._topic(r.topic_id)
            if t.solution_id == r.id:
                t.solution_id = None
            t.reply_count = max(0, t.reply_count - 1)
            self.replies.delete(r.id)
            self.topics.save(t)

    def hide_reply(self, actor: Actor, reply_id: UUID, hidden: bool) -> Reply:
        if not actor.is_staff:
            raise PermissionDenied()
        with self.uow():
            r = self._reply(reply_id)
            r.hidden = hidden
            self.replies.save(r)
        return r

    def mark_solution(self, actor: Actor, topic_id: UUID, reply_id: UUID | None) -> Topic:
        with self.uow():
            t = self._topic(topic_id)
            t.mark_solution(actor, self._reply(reply_id) if reply_id else None)
            self.topics.save(t)
        return t
