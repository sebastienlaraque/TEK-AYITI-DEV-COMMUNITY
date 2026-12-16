"""Cas d'usage du live coding. Les salles vivent en mémoire (port RoomStore) : rien n'est écrit en base."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any
from uuid import UUID

from shared.application.ports import Clock
from shared.domain.actor import Actor
from shared.domain.errors import NotFound, RateLimited
from shared.domain.ids import new_id

from ..domain.model import LiveRoom, Participant, RunOutput
from ..domain.ports import RoomStore

MAX_OPEN_ROOMS = 20


@dataclass(frozen=True)
class Who:
    """Utilisateur connecté, tel que l'interface le connaît (identité + nom affiché)."""

    actor: Actor
    name: str

    @property
    def participant(self) -> Participant:
        return Participant(self.actor.id, self.name, self.actor.role)


def snapshot(room: LiveRoom) -> dict[str, Any]:
    """État complet d'une salle, envoyé à chaque participant qui arrive."""
    return {
        "id": str(room.id),
        "title": room.title,
        "host": _person(room.host),
        "code": room.code,
        "version": room.version,
        "writer_id": str(room.writer_id) if room.writer_id else None,
        "open": room.open,
        "viewers": [_person(p) for p in room.viewers.values()],
        "last_run": run_payload(room.last_run) if room.last_run else None,
        "created_at": room.created_at.isoformat(),
    }


def summary(room: LiveRoom) -> dict[str, Any]:
    return {
        "id": str(room.id), "title": room.title, "host": _person(room.host),
        "viewers": len(room.viewers), "created_at": room.created_at.isoformat(),
    }


def run_payload(run: RunOutput) -> dict[str, Any]:
    return {"by": str(run.by), "output": run.output, "ok": run.ok, "at": run.at.isoformat()}


def _person(p: Participant) -> dict[str, str]:
    return {"id": str(p.id), "name": p.name, "role": p.role}


class LiveCoding:
    def __init__(self, store: RoomStore, clock: Clock) -> None:
        self.store, self.clock = store, clock

    # ---- salles ---------------------------------------------------------------------------------
    def start(self, who: Who, title: str) -> LiveRoom:
        if len(self.store.open_rooms()) >= MAX_OPEN_ROOMS:
            raise RateLimited("Trop de séances ouvertes en même temps. Fermez-en une avant d'en ouvrir une autre.")
        room = LiveRoom.start(new_id(), who.actor, who.name, title, self.clock.now())
        self.store.add(room)
        return room

    def list_open(self) -> list[LiveRoom]:
        return sorted(self.store.open_rooms(), key=lambda r: r.created_at, reverse=True)

    def get(self, room_id: UUID) -> LiveRoom:
        room = self.store.get(room_id)
        if room is None or not room.open:
            raise NotFound("Séance de live coding introuvable ou terminée.")
        return room

    def close(self, who: Who, room_id: UUID) -> None:
        self.get(room_id)
        self.store.mutate(room_id, lambda r: r.close(who.actor))
        self.store.remove(room_id)

    # ---- présence -------------------------------------------------------------------------------
    def join(self, who: Who, room_id: UUID) -> dict[str, Any]:
        self.get(room_id)

        def apply(r: LiveRoom) -> dict[str, Any]:
            r.join(who.participant)
            return snapshot(r)

        return self.store.mutate(room_id, apply)

    def leave(self, who: Who, room_id: UUID) -> dict[str, Any] | None:
        if self.store.get(room_id) is None:
            return None

        def apply(r: LiveRoom) -> dict[str, Any]:
            r.leave(who.actor.id)
            return snapshot(r)

        return self.store.mutate(room_id, apply)

    # ---- main, code, exécution ------------------------------------------------------------------
    def pass_to(self, who: Who, room_id: UUID, user_id: UUID) -> dict[str, Any]:
        self.get(room_id)

        def apply(r: LiveRoom) -> dict[str, Any]:
            r.pass_to(who.actor, user_id)
            return snapshot(r)

        return self.store.mutate(room_id, apply)

    def release(self, who: Who, room_id: UUID) -> dict[str, Any]:
        self.get(room_id)

        def apply(r: LiveRoom) -> dict[str, Any]:
            r.release(who.actor)
            return snapshot(r)

        return self.store.mutate(room_id, apply)

    def edit(self, who: Who, room_id: UUID, code: str, base_version: int) -> int:
        self.get(room_id)

        def apply(r: LiveRoom) -> int:
            r.edit(who.actor, code, base_version)
            return r.version

        return self.store.mutate(room_id, apply)

    def publish_run(self, who: Who, room_id: UUID, output: str, ok: bool) -> dict[str, Any]:
        self.get(room_id)
        now = self.clock.now()
        return self.store.mutate(room_id, lambda r: run_payload(r.publish_run(who.actor, output, ok, now)))
