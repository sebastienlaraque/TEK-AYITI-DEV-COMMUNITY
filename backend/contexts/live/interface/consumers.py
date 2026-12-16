"""WebSocket du live coding : /ws/live/<room_id>/.

Client → serveur : {"op": "edit", "code", "version"} · {"op": "pass", "user_id"} · {"op": "release"}
                   {"op": "running"} · {"op": "run", "output", "ok"}
Serveur → client : state · update · writer · viewers · running · run · closed · error
L'exécution reste dans le navigateur du rédacteur (Pyodide) : le serveur ne fait que relayer la sortie.
"""

from __future__ import annotations

import asyncio
import time
from typing import Any
from uuid import UUID

from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncJsonWebsocketConsumer

from shared.domain.actor import Actor
from shared.domain.errors import DomainError, RateLimited, ValidationError
from shared.interface.ws_auth import session_still_valid

from ..application.use_cases import Who
from ..infrastructure import container

CLOSE_UNAUTHENTICATED = 4401
CLOSE_SESSION_EXPIRED = 4001  # le navigateur rafraîchit sa session puis se reconnecte
CLOSE_NOT_FOUND = 4404
CLOSE_TOO_MANY = 4429
MAX_MESSAGE_BYTES = 256 * 1024
# Messages par connexion : rafale de BURST, puis RATE par seconde (la frappe est déjà regroupée côté navigateur).
RATE_PER_SECOND = 10.0
BURST = 30.0
SESSION_RECHECK_SECONDS = 60  # compte désactivé, rôle changé ou déconnexion partout : connexion coupée


def group_name(room_id: UUID | str) -> str:
    return f"live.{room_id}"


class LiveRoomConsumer(AsyncJsonWebsocketConsumer):
    room_id: UUID
    who: Who

    async def connect(self) -> None:
        user = self.scope.get("user")
        if user is None:
            await self.close(code=CLOSE_UNAUTHENTICATED)
            return
        self.who = Who(Actor(id=user.pk, role=str(user.role)), str(user.full_name or ""))
        try:
            self.room_id = UUID(str(self.scope["url_route"]["kwargs"]["room_id"]))
            state = container.live().join(self.who, self.room_id)
        except RateLimited:
            await self.close(code=CLOSE_TOO_MANY)
            return
        except (ValueError, DomainError):
            await self.close(code=CLOSE_NOT_FOUND)
            return
        self.joined = True
        self._tokens, self._last = BURST, time.monotonic()
        await self.channel_layer.group_add(group_name(self.room_id), self.channel_name)
        await self.accept()
        self._watchdog = asyncio.ensure_future(self._watch_session(user.pk, int(user.session_version)))  # P2, P9
        await self.send_json({"type": "state", "room": state})
        await self._broadcast_presence(state)

    async def _watch_session(self, user_id: Any, session_version: int) -> None:
        """Ferme la connexion à l'expiration du jeton d'accès (15 min) ou dès que la session est révoquée :
        le jeton n'est vérifié qu'à l'ouverture, une connexion ne doit pas lui survivre."""
        expires_at = float(self.scope.get("token_exp") or 0)
        try:
            while True:
                await asyncio.sleep(max(0.0, min(SESSION_RECHECK_SECONDS, expires_at - time.time())))
                if time.time() >= expires_at or not await database_sync_to_async(session_still_valid)(
                        user_id, session_version, str(self.scope.get("token_jti") or "")):
                    await self.close(code=CLOSE_SESSION_EXPIRED)
                    return
        except asyncio.CancelledError:
            pass

    def _allow_message(self) -> bool:
        now = time.monotonic()
        self._tokens = min(BURST, self._tokens + (now - self._last) * RATE_PER_SECOND)
        self._last = now
        if self._tokens < 1:
            return False
        self._tokens -= 1
        return True

    async def disconnect(self, code: int) -> None:
        watchdog = getattr(self, "_watchdog", None)
        if watchdog is not None:
            watchdog.cancel()
        if not getattr(self, "joined", False):
            return  # connexion refusée (salle pleine, introuvable) : rien à retirer de la salle
        await self.channel_layer.group_discard(group_name(self.room_id), self.channel_name)
        state = container.live().leave(self.who, self.room_id)
        if state is not None:
            await self._broadcast_presence(state)

    async def receive(self, text_data: str | None = None, bytes_data: bytes | None = None, **kwargs: Any) -> None:
        if not self._allow_message():
            return  # trop de messages : ignorés en silence (une réponse par message serait elle-même un flot)
        if text_data is None or len(text_data.encode()) > MAX_MESSAGE_BYTES:
            await self._error(ValidationError("Message refusé (vide ou trop volumineux)."))
            return
        await super().receive(text_data=text_data, bytes_data=bytes_data, **kwargs)

    async def receive_json(self, content: Any, **kwargs: Any) -> None:
        if not isinstance(content, dict):
            await self._error(ValidationError("Message invalide."))
            return
        live, room, op = container.live(), self.room_id, content.get("op")
        try:
            if op == "edit":
                code, base = content.get("code"), content.get("version")
                if not isinstance(code, str) or not isinstance(base, int):
                    raise ValidationError("Modification invalide.")
                version = live.edit(self.who, room, code, base)
                await self._group({"event": "update", "code": code, "version": version, "by": str(self.who.actor.id)})
            elif op in ("pass", "release"):
                if op == "pass":
                    state = live.pass_to(self.who, room, UUID(str(content.get("user_id"))))
                else:
                    state = live.release(self.who, room)
                await self._group({"event": "writer", "writer_id": state["writer_id"], "version": state["version"]})
            elif op == "running":
                if live.get(room).writer_id != self.who.actor.id:
                    raise ValidationError("Seule la personne qui a la main peut lancer le code.")
                await self._group({"event": "running", "by": str(self.who.actor.id)})
            elif op == "run":
                output, ok = content.get("output"), content.get("ok")
                if not isinstance(output, str) or not isinstance(ok, bool):
                    raise ValidationError("Résultat d'exécution invalide.")
                await self._group({"event": "run", "run": live.publish_run(self.who, room, output, ok)})
            else:
                raise ValidationError("Opération inconnue.")
        except ValueError:
            await self._error(ValidationError("Identifiant invalide."))
        except DomainError as exc:
            await self._error(exc)

    # ---- diffusion ------------------------------------------------------------------------------
    async def _group(self, payload: dict[str, Any]) -> None:
        await self.channel_layer.group_send(group_name(self.room_id), {"type": "room.event", "payload": payload})

    async def _broadcast_presence(self, state: dict[str, Any]) -> None:
        await self._group({"event": "viewers", "viewers": state["viewers"], "writer_id": state["writer_id"]})

    async def room_event(self, message: dict[str, Any]) -> None:
        payload = dict(message["payload"])
        await self.send_json({"type": payload.pop("event"), **payload})

    async def room_closed(self, message: dict[str, Any]) -> None:
        await self.send_json({"type": "closed"})
        await self.close()

    async def _error(self, exc: DomainError) -> None:
        await self.send_json({"type": "error", "code": exc.code, "message": exc.message, "details": exc.details})
