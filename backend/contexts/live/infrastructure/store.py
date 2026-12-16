"""Salles en mémoire du processus. Suffisant avec un seul processus web (WEB_CONCURRENCY=1, cas actuel sur Render).
Pour plusieurs processus, il faudra une couche partagée (Render Key Value) pour les salles ET pour Channels."""

from __future__ import annotations

import threading
from collections.abc import Callable
from typing import TypeVar
from uuid import UUID

from shared.domain.errors import NotFound

from ..domain.model import LiveRoom

T = TypeVar("T")


class InMemoryRoomStore:
    def __init__(self) -> None:
        self._rooms: dict[UUID, LiveRoom] = {}
        self._lock = threading.RLock()

    def add(self, room: LiveRoom) -> None:
        with self._lock:
            self._rooms[room.id] = room

    def get(self, room_id: UUID) -> LiveRoom | None:
        with self._lock:
            return self._rooms.get(room_id)

    def open_rooms(self) -> list[LiveRoom]:
        with self._lock:
            return [r for r in self._rooms.values() if r.open]

    def mutate(self, room_id: UUID, fn: Callable[[LiveRoom], T]) -> T:
        with self._lock:
            room = self._rooms.get(room_id)
            if room is None:
                raise NotFound("Séance de live coding introuvable ou terminée.")
            return fn(room)

    def remove(self, room_id: UUID) -> None:
        with self._lock:
            self._rooms.pop(room_id, None)
