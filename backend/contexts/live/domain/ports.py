from collections.abc import Callable
from typing import Protocol, TypeVar
from uuid import UUID

from .model import LiveRoom

T = TypeVar("T")


class RoomStore(Protocol):
    """Salles ouvertes. `mutate` applique une fonction à une salle de façon atomique (verrou)."""

    def add(self, room: LiveRoom) -> None: ...
    def get(self, room_id: UUID) -> LiveRoom | None: ...
    def open_rooms(self) -> list[LiveRoom]: ...
    def mutate(self, room_id: UUID, fn: Callable[[LiveRoom], T]) -> T: ...
    def remove(self, room_id: UUID) -> None: ...
