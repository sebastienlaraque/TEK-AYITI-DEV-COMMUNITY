from datetime import datetime
from typing import Any
from uuid import UUID

from django.contrib.auth import get_user_model
from django.db.models import Count, F, Q, QuerySet
from django.db.models.functions import Greatest
from django.utils import timezone

from contexts.exercises.infrastructure import models as ex

from ..domain.model import (
    ApprovalStatus,
    Community,
    CommunityVisibility,
    ExerciseInfo,
    MembershipStatus,
    Message,
    Reply,
    Topic,
)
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

    def find_by_email(self, email: str) -> UUID | None:
        pk = get_user_model().objects.filter(email__iexact=email, status="active").values_list("pk", flat=True).first()
        return pk if isinstance(pk, UUID) else None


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


_TOPIC = ("title", "body", "tags", "exercise_id", "community_id", "created_at", "updated_at", "last_activity_at",
          "pinned", "locked", "hidden", "solution_id", "reply_count")


def _topic(r: m.Topic) -> Topic:
    return Topic(id=r.id, author_id=r.author_id, **{f: getattr(r, f) for f in _TOPIC})


class DjangoTopicRepository:
    def get(self, topic_id: UUID) -> Topic | None:
        r = m.Topic.objects.filter(pk=topic_id).first()
        return _topic(r) if r else None

    def add(self, t: Topic) -> None:
        m.Topic.objects.create(id=t.id, author_id=t.author_id, **{f: getattr(t, f) for f in _TOPIC})

    def save(self, t: Topic) -> None:
        # reply_count n'est jamais réécrit ici : une modification du sujet faite pendant qu'une réponse arrive
        # écraserait le compteur avec une valeur périmée. Il ne change que par add_to_reply_count.
        m.Topic.objects.filter(pk=t.id).update(**{f: getattr(t, f) for f in _TOPIC if f != "reply_count"})

    def add_to_reply_count(self, topic_id: UUID, delta: int) -> None:
        m.Topic.objects.filter(pk=topic_id).update(reply_count=Greatest(F("reply_count") + delta, 0))

    def delete(self, topic_id: UUID) -> None:
        m.Topic.objects.filter(pk=topic_id).update(solution=None)
        m.Topic.objects.filter(pk=topic_id).delete()

    def search(self, *, search: str | None, tag: str | None, include_hidden: bool, viewer_id: UUID,
               offset: int, limit: int, community_id: UUID | None = None,
               readable_communities: set[UUID] | None = None) -> tuple[list[Topic], int]:
        qs = m.Topic.objects.all()
        if community_id is not None:
            qs = qs.filter(community_id=community_id)
        if readable_communities is not None:
            qs = qs.filter(Q(community__isnull=True) | Q(community_id__in=readable_communities))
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




def _community(r: m.Community) -> Community:
    return Community(id=r.id, name=r.name, slug=r.slug, description=r.description,
                     visibility=CommunityVisibility(r.visibility), created_by=r.created_by_id, created_at=r.created_at,
                     archived=r.archived, member_count=getattr(r, "n_members", 0), topic_count=getattr(r, "n_topics", 0),
                     manager_id=r.manager_id, image_version=r.image_version, pending_count=getattr(r, "n_pending", 0),
                     approval_status=ApprovalStatus(r.approval_status), category=r.category, objective=r.objective,
                     rules=r.rules, rejection_reason=r.rejection_reason, decided_by=r.decided_by_id,
                     decided_at=r.decided_at)


class DjangoCommunityRepository:
    def _qs(self) -> QuerySet[m.Community]:
        approved, pending = Q(memberships__status="approved"), Q(memberships__status="pending")
        return m.Community.objects.annotate(n_members=Count("memberships", filter=approved, distinct=True),
                                            n_pending=Count("memberships", filter=pending, distinct=True),
                                            n_topics=Count("topics", distinct=True))

    def get(self, community_id: UUID) -> Community | None:
        r = self._qs().filter(pk=community_id).first()
        return _community(r) if r else None

    def slug_exists(self, slug: str, exclude: UUID | None = None) -> bool:
        qs = m.Community.objects.filter(slug=slug)
        return (qs.exclude(pk=exclude) if exclude else qs).exists()

    def add(self, c: Community) -> None:
        m.Community.objects.create(id=c.id, name=c.name, slug=c.slug, description=c.description,
                                   visibility=c.visibility.value, archived=c.archived, created_by_id=c.created_by,
                                   manager_id=c.manager_id, created_at=c.created_at or timezone.now(),
                                   approval_status=c.approval_status.value, category=c.category, objective=c.objective,
                                   rules=c.rules, rejection_reason=c.rejection_reason, decided_by_id=c.decided_by,
                                   decided_at=c.decided_at)

    def save(self, c: Community) -> None:
        m.Community.objects.filter(pk=c.id).update(name=c.name, slug=c.slug, description=c.description,
                                                   visibility=c.visibility.value, archived=c.archived,
                                                   manager_id=c.manager_id, approval_status=c.approval_status.value,
                                                   category=c.category, objective=c.objective, rules=c.rules,
                                                   rejection_reason=c.rejection_reason, decided_by_id=c.decided_by,
                                                   decided_at=c.decided_at)

    def delete(self, community_id: UUID) -> None:
        m.Community.objects.filter(pk=community_id).delete()

    def all(self, *, include_archived: bool) -> list[Community]:
        qs = self._qs()
        if not include_archived:
            qs = qs.filter(archived=False)
        return [_community(r) for r in qs]

    def memberships(self, user_id: UUID) -> set[UUID]:
        return set(m.Membership.objects.filter(user_id=user_id, status="approved").values_list("community_id", flat=True))

    def is_member(self, community_id: UUID, user_id: UUID) -> bool:
        return m.Membership.objects.filter(community_id=community_id, user_id=user_id, status="approved").exists()

    def status_of(self, community_id: UUID, user_id: UUID) -> MembershipStatus | None:
        s = m.Membership.objects.filter(community_id=community_id, user_id=user_id).values_list("status", flat=True).first()
        return MembershipStatus(s) if s else None

    def statuses(self, user_id: UUID) -> dict[UUID, MembershipStatus]:
        return {c: MembershipStatus(s) for c, s in
                m.Membership.objects.filter(user_id=user_id).values_list("community_id", "status")}

    def set_status(self, community_id: UUID, user_id: UUID, status: MembershipStatus, *, decided_by: UUID | None = None,
                   when: datetime | None = None) -> None:
        m.Membership.objects.update_or_create(community_id=community_id, user_id=user_id, defaults={
            "status": status.value, "decided_by_id": decided_by, "decided_at": when})

    def requests(self, community_id: UUID, status: MembershipStatus) -> list[tuple[UUID, datetime]]:
        return list(m.Membership.objects.filter(community_id=community_id, status=status.value).order_by("joined_at")
                    .values_list("user_id", "joined_at"))

    def add_member(self, community_id: UUID, user_id: UUID) -> None:
        self.set_status(community_id, user_id, MembershipStatus.APPROVED, when=timezone.now())

    def set_image(self, community_id: UUID, image: bytes | None) -> None:
        m.Community.objects.filter(pk=community_id).update(image=image, image_version=F("image_version") + 1)

    def remove_member(self, community_id: UUID, user_id: UUID) -> None:
        m.Membership.objects.filter(community_id=community_id, user_id=user_id).delete()

    def members(self, community_id: UUID) -> list[UUID]:
        return list(m.Membership.objects.filter(community_id=community_id, status="approved").order_by("joined_at")
                    .values_list("user_id", flat=True))

    def closed_ids(self) -> set[UUID]:
        return set(m.Community.objects.filter(visibility="closed").values_list("id", flat=True))


def load_community_image(community_id: UUID) -> bytes | None:
    data = m.Community.objects.filter(pk=community_id).values_list("image", flat=True).first()
    return bytes(data) if data else None
