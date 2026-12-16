from shared.infrastructure.adapters import SystemClock

from ..application.use_cases import LiveCoding
from .store import InMemoryRoomStore

# Une seule instance par processus : les salles et les connexions WebSocket vivent dans le même processus.
store = InMemoryRoomStore()


def live() -> LiveCoding:
    return LiveCoding(store, SystemClock())
