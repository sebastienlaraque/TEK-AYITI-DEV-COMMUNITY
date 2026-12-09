"""Communauté : discussions privées liées à un exercice, et forum d'entraide (questions / réponses)."""

import re
from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum
from uuid import UUID

from shared.domain.actor import Actor
from shared.domain.errors import Conflict, PermissionDenied, ValidationError

_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
MESSAGE_MAX = 2000
TITLE_MIN, TITLE_MAX = 5, 200
BODY_MAX = 10_000
MAX_TAGS, TAG_MAX = 5, 30


def clean_text(text: str, *, field_name: str, max_len: int, min_len: int = 1) -> str:
    """Retire les caractères de contrôle ; le texte est toujours affiché comme du texte (jamais comme du HTML)."""
    text = _CONTROL.sub("", text or "").strip()
    if len(text) < min_len:
        raise ValidationError("Ce champ est trop court." if min_len > 1 else "Ce champ est vide.",
                              details={field_name: ["too_short"]})
    if len(text) > max_len:
        raise ValidationError(f"Texte trop long ({max_len} caractères maximum).", details={field_name: ["too_long"]})
    return text


def clean_tags(tags: list[str]) -> list[str]:
    out: list[str] = []
    for t in tags or []:
        t = re.sub(r"[^\w+#.\- ]", "", _CONTROL.sub("", t)).strip().lower()[:TAG_MAX]
        if t and t not in out:
            out.append(t)
    if len(out) > MAX_TAGS:
        raise ValidationError(f"{MAX_TAGS} étiquettes maximum.", details={"tags": ["too_many"]})
    return out


# ---------------------------------------------------------------- discussions liées à un exercice
@dataclass(frozen=True)
class ExerciseInfo:
    id: UUID
    title: str
    author_id: UUID
    status: str


@dataclass
class Message:
    id: UUID
    exercise_id: UUID
    student_id: UUID
    author_id: UUID
    content: str
    sent_at: datetime
    read_at: datetime | None = None

    def from_student_side(self) -> bool:
        return self.author_id == self.student_id


def conversation_student(actor: Actor, exercise: ExerciseInfo, student_id: UUID | None) -> UUID:
    """Étudiant de la conversation, après contrôle des droits. Un étudiant ne voit que la sienne ;
    un professeur seulement celles de ses exercices ; un administrateur toutes."""
    if actor.is_student:
        if exercise.status == "draft":
            raise PermissionDenied("Exercice introuvable.")
        if student_id is not None and student_id != actor.id:
            raise PermissionDenied("Vous ne pouvez pas lire la conversation d'un autre étudiant.")
        return actor.id
    if not (actor.is_admin or (actor.is_staff and exercise.author_id == actor.id)):
        raise PermissionDenied("Seul le professeur de cet exercice (ou un administrateur) participe à ces discussions.")
    if student_id is None:
        raise ValidationError("Précisez l'étudiant de la conversation.", details={"student_id": ["required"]})
    return student_id


def is_unread_for(actor: Actor, m: Message) -> bool:
    if m.read_at is not None:
        return False
    return m.author_id != actor.id if actor.is_student else m.from_student_side()


# ---------------------------------------------------------------- forum
@dataclass
class Topic:
    id: UUID
    author_id: UUID
    title: str
    body: str
    tags: list[str] = field(default_factory=list)
    exercise_id: UUID | None = None
    community_id: UUID | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None
    last_activity_at: datetime | None = None
    pinned: bool = False
    locked: bool = False
    hidden: bool = False
    solution_id: UUID | None = None
    reply_count: int = 0

    def can_edit(self, actor: Actor) -> bool:
        return actor.id == self.author_id or actor.is_admin

    def ensure_editable_by(self, actor: Actor) -> None:
        if not self.can_edit(actor):
            raise PermissionDenied("Seul l'auteur (ou un administrateur) peut modifier ce sujet.")

    def ensure_visible_to(self, actor: Actor) -> None:
        if self.hidden and not actor.is_staff and actor.id != self.author_id:
            raise PermissionDenied("Ce sujet a été masqué par la modération.")

    def ensure_accepts_replies(self, actor: Actor) -> None:
        if self.hidden:
            raise Conflict("Ce sujet a été masqué par la modération.")
        if self.locked and not actor.is_staff:
            raise Conflict("Ce sujet est fermé : les réponses ne sont plus possibles.")

    def mark_solution(self, actor: Actor, reply: "Reply | None") -> None:
        if not (actor.id == self.author_id or actor.is_staff):
            raise PermissionDenied("Seul l'auteur du sujet ou un professeur peut choisir la bonne réponse.")
        if reply is not None and reply.topic_id != self.id:
            raise ValidationError("Cette réponse n'appartient pas au sujet.")
        self.solution_id = reply.id if reply else None


@dataclass
class Reply:
    id: UUID
    topic_id: UUID
    author_id: UUID
    body: str
    created_at: datetime | None = None
    updated_at: datetime | None = None
    hidden: bool = False

    def ensure_editable_by(self, actor: Actor) -> None:
        if not (actor.id == self.author_id or actor.is_admin):
            raise PermissionDenied("Seul l'auteur (ou un administrateur) peut modifier cette réponse.")


# ---------------------------------------------------------------- communautés (espaces créés par les administrateurs)
class MembershipStatus(StrEnum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"


class CommunityVisibility(StrEnum):
    OPEN = "open"  # tout le monde peut rejoindre
    CLOSED = "closed"  # seuls les administrateurs ajoutent les membres ; contenu réservé aux membres


class ApprovalStatus(StrEnum):
    """Validation d'une communauté : un professeur propose (PENDING), un administrateur approuve ou refuse."""

    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"


CATEGORY_MAX = 50
OBJECTIVE_MAX = 300
RULES_MAX = 2000
REJECT_REASON_MAX = 500


_SLUG = re.compile(r"[^a-z0-9]+")


def slugify(name: str) -> str:
    import unicodedata

    plain = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    return _SLUG.sub("-", plain).strip("-")[:60] or "communaute"


@dataclass
class Community:
    id: UUID
    name: str
    slug: str
    description: str
    visibility: CommunityVisibility
    created_by: UUID
    created_at: datetime | None = None
    archived: bool = False
    member_count: int = 0
    topic_count: int = 0
    manager_id: UUID | None = None
    image_version: int = 0
    pending_count: int = 0
    approval_status: ApprovalStatus = ApprovalStatus.APPROVED
    category: str = ""
    objective: str = ""
    rules: str = ""
    rejection_reason: str = ""
    decided_by: UUID | None = None
    decided_at: datetime | None = None

    @staticmethod
    def clean(name: str, description: str) -> tuple[str, str]:
        return (clean_text(name, field_name="name", max_len=80, min_len=3),
                _CONTROL.sub("", description or "").strip()[:500])

    @staticmethod
    def clean_request(category: str, objective: str, rules: str) -> tuple[str, str, str]:
        """Champs propres à une demande de création (catégorie, objectif, règles) : texte simple, bornes de taille."""
        def trim(value: str, max_len: int) -> str:
            return _CONTROL.sub("", value or "").strip()[:max_len]

        return trim(category, CATEGORY_MAX), trim(objective, OBJECTIVE_MAX), trim(rules, RULES_MAX)

    @property
    def is_published(self) -> bool:
        """Visible comme communauté active (après validation administrative)."""
        return self.approval_status is ApprovalStatus.APPROVED

    def ensure_managed_by(self, actor: Actor) -> None:
        if not actor.is_admin:
            raise PermissionDenied("Seuls les administrateurs gèrent les communautés.")

    def visible_to(self, actor: Actor, is_member: bool) -> bool:
        """Une communauté non validée (en attente / refusée) n'est visible que de son auteur et des administrateurs."""
        if not self.is_published:
            return actor.is_admin or actor.id == self.created_by
        return self.visibility is CommunityVisibility.OPEN or is_member or actor.is_staff

    def can_read(self, actor: Actor, is_member: bool) -> bool:
        return self.visible_to(actor, is_member)

    def ensure_request_editable_by(self, actor: Actor) -> None:
        """Une demande encore EN ATTENTE peut être modifiée par son auteur (le professeur) ou un administrateur."""
        if self.approval_status is not ApprovalStatus.PENDING:
            raise Conflict("Cette demande a déjà été traitée : elle n'est plus modifiable.")
        if not (actor.is_admin or actor.id == self.created_by):
            raise PermissionDenied("Seul l'auteur de la demande (ou un administrateur) peut la modifier.")

    def ensure_decidable_by(self, actor: Actor) -> None:
        if not actor.is_admin:
            raise PermissionDenied("Seul un administrateur approuve ou refuse une demande de communauté.")
        if self.approval_status is not ApprovalStatus.PENDING:
            raise Conflict("Cette demande a déjà été traitée.")

    def ensure_can_post(self, actor: Actor, is_member: bool) -> None:
        if not self.is_published:
            raise Conflict("Cette communauté n'est pas encore validée.")
        if self.archived:
            raise Conflict("Cette communauté est archivée : les nouvelles publications sont fermées.")
        if not (is_member or actor.is_staff):
            raise PermissionDenied("Rejoignez la communauté pour y publier.")

    def ensure_joinable(self) -> None:
        if not self.is_published:
            raise Conflict("Cette communauté n'est pas encore disponible.")
        if self.archived:
            raise Conflict("Cette communauté est archivée.")
        if self.visibility is CommunityVisibility.CLOSED:
            raise PermissionDenied("Communauté fermée : un administrateur doit vous y ajouter.")


def join_request_status(current: MembershipStatus | None, actor: Actor) -> MembershipStatus:
    """Statut d'une nouvelle demande d'adhésion. Pas de doublon ; un refus est définitif (l'admin peut ajouter)."""
    if current is MembershipStatus.APPROVED:
        raise Conflict("Vous êtes déjà membre de cette communauté.")
    if current is MembershipStatus.PENDING:
        raise Conflict("Votre demande est déjà en attente de validation.")
    if current is MembershipStatus.REJECTED:
        raise PermissionDenied("Votre demande a été refusée par un administrateur.")
    return MembershipStatus.APPROVED if actor.is_admin else MembershipStatus.PENDING
