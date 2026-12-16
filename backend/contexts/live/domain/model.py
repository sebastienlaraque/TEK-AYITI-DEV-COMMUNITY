"""Salle de live coding (modèle de l'app classroom) : un éditeur partagé, un seul rédacteur à la fois.

Règles :
- seul un professeur ou un administrateur ouvre une salle ; il en est l'hôte ;
- l'hôte écrit par défaut ; l'hôte, tout professeur et tout administrateur peuvent passer la main
  à un participant connecté (ou la prendre eux-mêmes) ;
- le rédacteur peut rendre la main (elle revient à l'hôte) ;
- seul le rédacteur modifie le code et diffuse le résultat d'une exécution (exécutée dans son navigateur) ;
- seul l'hôte (ou un administrateur) ferme la salle.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from uuid import UUID

from shared.domain.actor import Actor
from shared.domain.errors import Conflict, PermissionDenied, RateLimited, ValidationError

MAX_CODE_CHARS = 100_000
MAX_OUTPUT_CHARS = 20_000
MAX_TITLE_CHARS = 120
MAX_CONNECTIONS_PER_USER = 5  # onglets ouverts par une même personne dans une salle (sinon : déni de service)


class RoomClosed(Conflict):
    code = "live_room_closed"
    default_message = "Cette séance de live coding est terminée."


class NotWriter(PermissionDenied):
    code = "live_not_writer"
    default_message = "Seule la personne qui a la main peut modifier le code."


@dataclass(frozen=True)
class Participant:
    id: UUID
    name: str
    role: str


@dataclass(frozen=True)
class RunOutput:
    by: UUID
    output: str
    ok: bool
    at: datetime


@dataclass
class LiveRoom:
    id: UUID
    title: str
    host: Participant
    created_at: datetime
    code: str = ""
    version: int = 0
    writer_id: UUID | None = None
    open: bool = True
    last_run: RunOutput | None = None
    viewers: dict[UUID, Participant] = field(default_factory=dict)
    # nombre de connexions par participant (plusieurs onglets possibles)
    _connections: dict[UUID, int] = field(default_factory=dict, repr=False)

    @staticmethod
    def start(room_id: UUID, actor: Actor, host_name: str, title: str, now: datetime) -> LiveRoom:
        if not actor.is_staff:
            raise PermissionDenied("Seul un professeur peut ouvrir une séance de live coding.")
        clean = " ".join(title.split())[:MAX_TITLE_CHARS]
        if not clean:
            raise ValidationError("Donnez un titre à la séance.", details={"title": "required"})
        host = Participant(actor.id, host_name, actor.role)
        return LiveRoom(id=room_id, title=clean, host=host, created_at=now, writer_id=actor.id)

    # ---- présence -------------------------------------------------------------------------------
    def join(self, who: Participant) -> None:
        self._ensure_open()
        if self._connections.get(who.id, 0) >= MAX_CONNECTIONS_PER_USER:
            raise RateLimited("Trop d'onglets ouverts sur cette séance. Fermez-en un pour continuer.")
        self.viewers[who.id] = who
        self._connections[who.id] = self._connections.get(who.id, 0) + 1

    def leave(self, user_id: UUID) -> None:
        left = self._connections.get(user_id, 0) - 1
        if left > 0:
            self._connections[user_id] = left
            return
        self._connections.pop(user_id, None)
        self.viewers.pop(user_id, None)
        if self.writer_id == user_id and user_id != self.host.id:
            self.writer_id = self.host.id  # le rédacteur est parti : la main revient à l'hôte

    # ---- main (stylo) ----------------------------------------------------------------------------
    def pass_to(self, actor: Actor, user_id: UUID) -> None:
        self._ensure_open()
        if not self.can_assign(actor):
            raise PermissionDenied("Seul un professeur ou un administrateur peut donner la main.")
        if user_id != self.host.id and user_id not in self.viewers:
            raise ValidationError("Cette personne n'est pas dans la séance.", details={"user_id": "not_in_room"})
        self.writer_id = user_id

    def release(self, actor: Actor) -> None:
        self._ensure_open()
        if actor.id != self.writer_id:
            raise NotWriter()
        self.writer_id = self.host.id

    # ---- code et exécution ----------------------------------------------------------------------
    def edit(self, actor: Actor, code: str, base_version: int) -> None:
        self._ensure_open()
        if actor.id != self.writer_id:
            raise NotWriter()
        if len(code) > MAX_CODE_CHARS:
            raise ValidationError("Code trop long.", details={"code": "too_long"})
        if base_version != self.version:
            # Un seul rédacteur : un écart vient d'un changement de main pendant la frappe.
            raise Conflict("Le code a changé entre-temps.", details={"version": self.version})
        self.code = code
        self.version += 1

    def publish_run(self, actor: Actor, output: str, ok: bool, now: datetime) -> RunOutput:
        self._ensure_open()
        if actor.id != self.writer_id:
            raise NotWriter("Seule la personne qui a la main peut lancer le code pour la classe.")
        self.last_run = RunOutput(actor.id, output[:MAX_OUTPUT_CHARS], ok, now)
        return self.last_run

    def close(self, actor: Actor) -> None:
        self._ensure_host(actor)
        self.open = False

    # ---- garde-fous -----------------------------------------------------------------------------
    def can_assign(self, actor: Actor) -> bool:
        return actor.is_staff or actor.id == self.host.id

    def can_manage(self, actor: Actor) -> bool:
        return actor.id == self.host.id or actor.is_admin

    def _ensure_host(self, actor: Actor) -> None:
        if not self.can_manage(actor):
            raise PermissionDenied("Seul le professeur qui anime la séance peut faire cela.")

    def _ensure_open(self) -> None:
        if not self.open:
            raise RoomClosed()
