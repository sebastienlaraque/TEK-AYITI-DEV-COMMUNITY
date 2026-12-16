"""Use cases Community : discussions d'exercice (privées) et forum d'entraide."""

from collections.abc import Callable
from dataclasses import dataclass
from uuid import UUID

from shared.application.ports import Clock, UnitOfWork
from shared.domain.actor import Actor
from shared.domain.errors import Conflict, NotFound, PermissionDenied, ValidationError
from shared.domain.ids import new_id

from ..domain.model import (
    BODY_MAX,
    MESSAGE_MAX,
    REJECT_REASON_MAX,
    TITLE_MAX,
    TITLE_MIN,
    ApprovalStatus,
    Community,
    CommunityVisibility,
    ExerciseInfo,
    MembershipStatus,
    Message,
    Reply,
    Topic,
    clean_tags,
    clean_text,
    conversation_student,
    is_unread_for,
    join_request_status,
    slugify,
)
from ..domain.ports import (
    CommunityRepository,
    ConversationRow,
    ExerciseLookup,
    MessageRepository,
    People,
    ReplyRepository,
    TopicRepository,
)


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
    community_id: UUID | None = None


class Forum:
    def __init__(self, topics: TopicRepository, replies: ReplyRepository, uow: UnitOfWork, clock: Clock,
                 communities: CommunityRepository | None = None) -> None:
        self.topics, self.replies, self.uow, self.clock, self.communities = topics, replies, uow, clock, communities

    def _community(self, community_id: UUID) -> Community:
        c = self.communities.get(community_id) if self.communities else None
        if c is None:
            raise NotFound("Communauté introuvable.")
        return c

    def _is_member(self, community_id: UUID, actor: Actor) -> bool:
        return bool(self.communities and self.communities.is_member(community_id, actor.id))

    def _ensure_readable(self, actor: Actor, community_id: UUID | None) -> None:
        if community_id is None:
            return
        if not self._community(community_id).can_read(actor, self._is_member(community_id, actor)):
            raise PermissionDenied("Cette communauté est réservée à ses membres.")

    def _ensure_can_post(self, actor: Actor, community_id: UUID | None) -> None:
        if community_id is not None:
            self._community(community_id).ensure_can_post(actor, self._is_member(community_id, actor))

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

    def search(self, actor: Actor, *, search: str | None, tag: str | None, offset: int, limit: int,
               community_id: UUID | None = None) -> tuple[list[Topic], int]:
        self._ensure_readable(actor, community_id)
        readable: set[UUID] | None = None
        if not actor.is_staff and self.communities is not None:  # communautés fermées : membres seulement
            mine = self.communities.memberships(actor.id)
            every = {c.id for c in self.communities.all(include_archived=True)}
            readable = every - (self.communities.closed_ids() - mine)
        return self.topics.search(search=(search or "").strip()[:100] or None, tag=(tag or "").strip().lower() or None,
                                  include_hidden=actor.is_staff, viewer_id=actor.id, offset=max(offset, 0),
                                  limit=max(1, min(limit, 50)), community_id=community_id, readable_communities=readable)

    def get(self, actor: Actor, topic_id: UUID) -> tuple[Topic, list[Reply]]:
        t = self._topic(topic_id)
        t.ensure_visible_to(actor)
        self._ensure_readable(actor, t.community_id)
        replies = [r for r in self.replies.for_topic(t.id) if not r.hidden or actor.is_staff or r.author_id == actor.id]
        return t, replies

    def create(self, actor: Actor, data: TopicInput) -> Topic:
        self._ensure_can_post(actor, data.community_id)
        now = self.clock.now()
        t = Topic(id=new_id(), author_id=actor.id,
                  title=clean_text(data.title, field_name="title", max_len=TITLE_MAX, min_len=TITLE_MIN),
                  body=clean_text(data.body, field_name="body", max_len=BODY_MAX), tags=clean_tags(data.tags),
                  exercise_id=data.exercise_id, community_id=data.community_id, created_at=now, updated_at=now,
                  last_activity_at=now)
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
            self._ensure_can_post(actor, t.community_id)
            now = self.clock.now()
            r = Reply(id=new_id(), topic_id=t.id, author_id=actor.id,
                      body=clean_text(body, field_name="body", max_len=BODY_MAX), created_at=now, updated_at=now)
            self.replies.add(r)
            t.last_activity_at, t.reply_count = now, t.reply_count + 1
            self.topics.save(t)
            self.topics.add_to_reply_count(t.id, 1)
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
            self.topics.add_to_reply_count(t.id, -1)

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


@dataclass
class CommunityInput:
    name: str
    description: str = ""
    visibility: str = "open"
    manager_email: str | None = None  # responsable (facultatif) ; "" pour retirer
    category: str = ""
    objective: str = ""
    rules: str = ""


class Communities:
    """Espaces de discussion créés et gérés par les administrateurs ; les membres y publient."""

    def __init__(self, communities: CommunityRepository, people: People, uow: UnitOfWork, clock: Clock) -> None:
        self.repo, self.people, self.uow, self.clock = communities, people, uow, clock

    def _get(self, community_id: UUID) -> Community:
        c = self.repo.get(community_id)
        if c is None:
            raise NotFound("Communauté introuvable.")
        return c

    @staticmethod
    def _visibility(value: str) -> CommunityVisibility:
        try:
            return CommunityVisibility(value)
        except ValueError as e:
            raise ValidationError("Visibilité inconnue.", details={"visibility": ["invalid"]}) from e

    def _unique_slug(self, name: str, exclude: UUID | None = None) -> str:
        base = slugify(name)
        slug, n = base, 2
        while self.repo.slug_exists(slug, exclude):
            slug, n = f"{base}-{n}", n + 1
        return slug

    def list_all(self, actor: Actor) -> tuple[list[Community], dict[UUID, MembershipStatus]]:
        statuses = self.repo.statuses(actor.id)
        mine = {c for c, s in statuses.items() if s is MembershipStatus.APPROVED}
        items = [c for c in self.repo.all(include_archived=actor.is_admin)
                 if c.is_published and c.visible_to(actor, c.id in mine)]
        return items, statuses

    def get(self, actor: Actor, community_id: UUID) -> tuple[Community, MembershipStatus | None]:
        c = self._get(community_id)
        status = self.repo.status_of(c.id, actor.id)
        member = status is MembershipStatus.APPROVED
        if not c.can_read(actor, member) or (c.archived and not actor.is_admin and not member):
            raise NotFound("Communauté introuvable.")
        return c, status

    def _manager(self, email: str | None, current: UUID | None) -> UUID | None:
        if email is None:
            return current
        if not email.strip():
            return None
        user_id = self.people.find_by_email(email.strip())
        if user_id is None:
            raise ValidationError("Responsable introuvable (aucun compte actif avec cet e-mail).",
                                  details={"manager_email": ["not_found"]})
        return user_id

    def create(self, actor: Actor, data: CommunityInput) -> Community:
        if not actor.is_admin:
            raise PermissionDenied("Seuls les administrateurs créent des communautés.")
        name, description = Community.clean(data.name, data.description)
        category, objective, rules = Community.clean_request(data.category, data.objective, data.rules)
        with self.uow():
            c = Community(id=new_id(), name=name, slug=self._unique_slug(name), description=description,
                          visibility=self._visibility(data.visibility), created_by=actor.id, created_at=self.clock.now(),
                          manager_id=self._manager(data.manager_email, None), category=category, objective=objective,
                          rules=rules)
            self.repo.add(c)
            self.repo.add_member(c.id, actor.id)  # le créateur en est membre
            if c.manager_id:
                self.repo.add_member(c.id, c.manager_id)
        return self._get(c.id)

    # ------------------------------------------------ demandes de création (professeurs → validation administrateur)
    def request_creation(self, actor: Actor, data: CommunityInput) -> Community:
        """Un professeur propose une communauté : enregistrée EN ATTENTE, l'auteur en est membre et responsable."""
        if not actor.is_staff:
            raise PermissionDenied("Seuls les professeurs et administrateurs peuvent proposer une communauté.")
        name, description = Community.clean(data.name, data.description)
        category, objective, rules = Community.clean_request(data.category, data.objective, data.rules)
        with self.uow():
            c = Community(id=new_id(), name=name, slug=self._unique_slug(name), description=description,
                          visibility=self._visibility(data.visibility), created_by=actor.id, created_at=self.clock.now(),
                          manager_id=actor.id, approval_status=ApprovalStatus.PENDING, category=category,
                          objective=objective, rules=rules)
            self.repo.add(c)
            self.repo.add_member(c.id, actor.id)
        return self._get(c.id)

    def creation_requests(self, actor: Actor, status: str = "pending") -> list[Community]:
        """Demandes de création : l'administrateur voit toutes les demandes (en attente et décidées) ;
        un professeur voit uniquement les siennes. `status` filtre (pending|approved|rejected|all)."""
        if not actor.is_staff:
            raise PermissionDenied("Réservé aux professeurs et administrateurs.")
        items = self.repo.all(include_archived=True)

        def is_request(c: Community) -> bool:  # née d'une demande : en attente, ou déjà décidée par un administrateur
            return c.approval_status is ApprovalStatus.PENDING or c.decided_at is not None

        if actor.is_admin:
            scope = [c for c in items if is_request(c)]
        else:
            scope = [c for c in items if c.created_by == actor.id and is_request(c)]
        if status and status != "all":
            try:
                wanted = ApprovalStatus(status)
            except ValueError as e:
                raise ValidationError("Statut inconnu.", details={"status": ["invalid"]}) from e
            scope = [c for c in scope if c.approval_status is wanted]
        return scope

    def decide_creation(self, actor: Actor, community_id: UUID, approve: bool, reason: str = "") -> Community:
        """L'administrateur approuve une demande (la communauté devient active) ou la refuse avec un motif obligatoire."""
        with self.uow():
            c = self._get(community_id)
            c.ensure_decidable_by(actor)
            if approve:
                c.approval_status, c.rejection_reason = ApprovalStatus.APPROVED, ""
            else:
                if not (reason or "").strip():
                    raise ValidationError("Indiquez le motif du refus.", details={"reason": ["required"]})
                c.approval_status = ApprovalStatus.REJECTED
                c.rejection_reason = clean_text(reason, field_name="reason", max_len=REJECT_REASON_MAX)
            c.decided_by, c.decided_at = actor.id, self.clock.now()
            self.repo.save(c)
        return self._get(c.id)

    def update_request(self, actor: Actor, community_id: UUID, data: CommunityInput) -> Community:
        """Modifier une demande encore EN ATTENTE (auteur ou administrateur)."""
        with self.uow():
            c = self._get(community_id)
            c.ensure_request_editable_by(actor)
            name, description = Community.clean(data.name, data.description)
            if name != c.name:
                c.name, c.slug = name, self._unique_slug(name, exclude=c.id)
            c.description, c.visibility = description, self._visibility(data.visibility)
            c.category, c.objective, c.rules = Community.clean_request(data.category, data.objective, data.rules)
            self.repo.save(c)
        return self._get(c.id)

    def update(self, actor: Actor, community_id: UUID, data: CommunityInput, archived: bool | None = None) -> Community:
        with self.uow():
            c = self._get(community_id)
            c.ensure_managed_by(actor)
            name, description = Community.clean(data.name, data.description)
            if name != c.name:
                c.name, c.slug = name, self._unique_slug(name, exclude=c.id)
            c.description, c.visibility = description, self._visibility(data.visibility)
            c.manager_id = self._manager(data.manager_email, c.manager_id)
            if c.manager_id:
                self.repo.add_member(c.id, c.manager_id)
            if archived is not None:
                c.archived = archived
            self.repo.save(c)
        return self._get(c.id)

    def delete(self, actor: Actor, community_id: UUID) -> None:
        with self.uow():
            c = self._get(community_id)
            c.ensure_managed_by(actor)
            if c.topic_count:
                raise Conflict("Cette communauté contient des sujets : archivez-la plutôt que de la supprimer.")
            self.repo.delete(c.id)

    def join(self, actor: Actor, community_id: UUID) -> MembershipStatus:
        """Demande d'adhésion (EN ATTENTE) ; un administrateur est accepté directement."""
        with self.uow():
            c = self._get(community_id)
            c.ensure_joinable()
            status = join_request_status(self.repo.status_of(c.id, actor.id), actor)
            self.repo.set_status(c.id, actor.id, status, when=self.clock.now())
        return status

    def requests(self, actor: Actor, community_id: UUID, status: str = "pending") -> list[tuple[UUID, object]]:
        c = self._get(community_id)
        c.ensure_managed_by(actor)
        try:
            wanted = MembershipStatus(status)
        except ValueError as e:
            raise ValidationError("Statut inconnu.", details={"status": ["invalid"]}) from e
        return list(self.repo.requests(c.id, wanted))

    def decide(self, actor: Actor, community_id: UUID, user_id: UUID, approve: bool) -> MembershipStatus:
        """L'administrateur accepte ou refuse une demande EN ATTENTE."""
        with self.uow():
            c = self._get(community_id)
            c.ensure_managed_by(actor)
            if self.repo.status_of(c.id, user_id) is not MembershipStatus.PENDING:
                raise Conflict("Aucune demande en attente pour cet utilisateur.")
            status = MembershipStatus.APPROVED if approve else MembershipStatus.REJECTED
            self.repo.set_status(c.id, user_id, status, decided_by=actor.id, when=self.clock.now())
        return status

    def set_image(self, actor: Actor, community_id: UUID, image: bytes | None | Callable[[], bytes | None]) -> None:
        """`image` peut être une fonction : l'image n'est alors décodée qu'APRÈS le contrôle des droits (audit P8),
        pour qu'un compte quelconque ne fasse pas travailler le serveur sur des images de 16 Mo."""
        c = self._get(community_id)
        c.ensure_managed_by(actor)
        data = image() if callable(image) else image
        with self.uow():
            self.repo.set_image(self._get(community_id).id, data)

    def leave(self, actor: Actor, community_id: UUID) -> None:
        with self.uow():
            self.repo.remove_member(self._get(community_id).id, actor.id)

    def members(self, actor: Actor, community_id: UUID) -> list[UUID]:
        c, status = self.get(actor, community_id)
        # Seuls les membres ACCEPTÉS : une demande en attente ou refusée ne donne pas accès à la liste.
        if not (status is MembershipStatus.APPROVED or actor.is_staff):
            raise PermissionDenied("Réservé aux membres.")
        return self.repo.members(c.id)

    def add_member(self, actor: Actor, community_id: UUID, email: str) -> UUID:
        with self.uow():
            c = self._get(community_id)
            c.ensure_managed_by(actor)
            user_id = self.people.find_by_email((email or "").strip())
            if user_id is None:
                raise NotFound("Aucun compte actif avec cette adresse e-mail.")
            self.repo.add_member(c.id, user_id)
        return user_id

    def remove_member(self, actor: Actor, community_id: UUID, user_id: UUID) -> None:
        with self.uow():
            c = self._get(community_id)
            c.ensure_managed_by(actor)
            self.repo.remove_member(c.id, user_id)
