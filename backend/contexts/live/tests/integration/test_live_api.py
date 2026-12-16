"""API REST + WebSocket du live coding, de bout en bout (ASGI réel, cookies d'authentification réels)."""

from typing import Any
from uuid import UUID

import pytest
from asgiref.sync import async_to_sync, sync_to_async
from channels.testing import WebsocketCommunicator

from config.asgi import application
from contexts.live.infrastructure import container

pytestmark = pytest.mark.django_db(transaction=True)


@pytest.fixture(autouse=True)
def _empty_store() -> None:
    container.store._rooms.clear()


def _cookie_header(client: Any) -> bytes:
    return "; ".join(f"{k}={m.value}" for k, m in client.cookies.items()).encode()


def _ws(room_id: str, client: Any | None, origin: bytes = b"http://localhost:5173") -> WebsocketCommunicator:
    headers = [(b"origin", origin)]
    if client is not None:
        headers.append((b"cookie", _cookie_header(client)))
    return WebsocketCommunicator(application, f"/ws/live/{room_id}/", headers=headers)


def test_rest_rooms_lifecycle(login_as) -> None:  # type: ignore[no-untyped-def]
    teacher, _ = login_as("mentor")
    student, _ = login_as("student")
    assert student.post("/api/v1/live/rooms/", {"title": "Boucles"}, format="json").status_code == 403
    r = teacher.post("/api/v1/live/rooms/", {"title": "Boucles"}, format="json")
    assert r.status_code == 201, r.content
    room_id = r.json()["id"]
    listed = student.get("/api/v1/live/rooms/").json()
    assert [x["title"] for x in listed] == ["Boucles"]
    assert student.get(f"/api/v1/live/rooms/{room_id}/").json()["code"] == ""
    assert student.delete(f"/api/v1/live/rooms/{room_id}/").status_code == 403
    assert teacher.delete(f"/api/v1/live/rooms/{room_id}/").status_code == 204
    assert student.get(f"/api/v1/live/rooms/{room_id}/").status_code == 404


def test_websocket_shared_editor(login_as) -> None:  # type: ignore[no-untyped-def]
    teacher, t_user = login_as("mentor")
    student, s_user = login_as("student")
    room_id = teacher.post("/api/v1/live/rooms/", {"title": "Boucles"}, format="json").json()["id"]

    async def scenario() -> None:
        # sans cookie, ou depuis un autre site : refusé
        anon = _ws(room_id, None)
        connected, code = await anon.connect()
        assert not connected and code == 4401
        evil = _ws(room_id, student, origin=b"https://evil.example")
        connected, _ = await evil.connect()
        assert not connected

        t = _ws(room_id, teacher)
        assert (await t.connect())[0]
        assert (await t.receive_json_from())["type"] == "state"
        assert (await t.receive_json_from())["type"] == "viewers"

        s = _ws(room_id, student)
        assert (await s.connect())[0]
        state = await s.receive_json_from()
        assert state["room"]["writer_id"] == str(t_user.id)
        viewers = await t.receive_json_from()
        assert {v["name"] for v in viewers["viewers"]} == {t_user.full_name, s_user.full_name}
        await s.receive_json_from()  # sa propre présence

        # l'élève ne peut pas écrire
        await s.send_json_to({"op": "edit", "code": "hack", "version": 0})
        err = await s.receive_json_from()
        assert err["type"] == "error" and err["code"] == "live_not_writer"

        # le professeur écrit : tout le monde reçoit le code
        await t.send_json_to({"op": "edit", "code": "print('salut')", "version": 0})
        for c in (t, s):
            upd = await c.receive_json_from()
            assert upd == {"type": "update", "code": "print('salut')", "version": 1, "by": str(t_user.id)}

        # il passe la main à l'élève, qui écrit et diffuse sa sortie
        await t.send_json_to({"op": "pass", "user_id": str(s_user.id)})
        for c in (t, s):
            assert (await c.receive_json_from())["writer_id"] == str(s_user.id)
        await s.send_json_to({"op": "edit", "code": "print(2)", "version": 1})
        for c in (t, s):
            assert (await c.receive_json_from())["version"] == 2
        await s.send_json_to({"op": "run", "output": "2\n", "ok": True})
        for c in (t, s):
            run = await c.receive_json_from()
            assert run["type"] == "run" and run["run"]["output"] == "2\n"

        # l'élève part : la main revient au professeur
        await s.disconnect()
        presence = await t.receive_json_from()
        assert presence["writer_id"] == str(t_user.id)
        await t.disconnect()

    async_to_sync(scenario)()


def test_closing_the_room_disconnects_everyone(login_as) -> None:  # type: ignore[no-untyped-def]
    teacher, _ = login_as("mentor")
    student, _ = login_as("student")
    room_id = teacher.post("/api/v1/live/rooms/", {"title": "Boucles"}, format="json").json()["id"]

    async def scenario() -> None:
        s = _ws(room_id, student)
        assert (await s.connect())[0]
        await s.receive_json_from()
        await s.receive_json_from()
        r = await sync_to_async(teacher.delete)(f"/api/v1/live/rooms/{room_id}/")
        assert r.status_code == 204
        assert (await s.receive_json_from())["type"] == "closed"
        assert (await s.receive_output())["type"] == "websocket.close"

    async_to_sync(scenario)()


def test_one_person_cannot_open_unlimited_connections(login_as) -> None:  # type: ignore[no-untyped-def]
    from contexts.live.domain.model import MAX_CONNECTIONS_PER_USER

    teacher, _ = login_as("mentor")
    student, _ = login_as("student")
    room_id = teacher.post("/api/v1/live/rooms/", {"title": "Boucles"}, format="json").json()["id"]

    async def scenario() -> None:
        opened = []
        for _ in range(MAX_CONNECTIONS_PER_USER):
            c = _ws(room_id, student)
            assert (await c.connect())[0]
            opened.append(c)
        extra = _ws(room_id, student)
        connected, code = await extra.connect()
        assert not connected and code == 4429
        # le refus ne retire pas l'une des connexions déjà ouvertes (sinon le plafond serait contournable)
        uid = await sync_to_async(_uid)(student)
        assert container.store.get(UUID(room_id))._connections[uid] == MAX_CONNECTIONS_PER_USER
        for c in opened:
            await c.disconnect()

    async_to_sync(scenario)()


def _uid(client: Any) -> Any:
    from rest_framework_simplejwt.tokens import AccessToken

    return UUID(str(AccessToken(client.cookies["tek_access"].value)["user_id"]))


def test_message_flood_is_dropped(login_as, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    from contexts.live.interface import consumers

    monkeypatch.setattr(consumers, "BURST", 3.0)
    monkeypatch.setattr(consumers, "RATE_PER_SECOND", 0.001)
    teacher, _ = login_as("mentor")
    student, _ = login_as("student")
    room_id = teacher.post("/api/v1/live/rooms/", {"title": "Boucles"}, format="json").json()["id"]

    async def scenario() -> None:
        s = _ws(room_id, student)
        assert (await s.connect())[0]
        await s.receive_json_from()
        await s.receive_json_from()
        for _ in range(10):
            await s.send_json_to({"op": "nope"})
        errors = 0
        while not await s.receive_nothing(timeout=0.2):
            errors += (await s.receive_json_from())["type"] == "error"
        assert errors == 3  # seuls les messages de la rafale autorisée ont reçu une réponse
        await s.disconnect()

    async_to_sync(scenario)()


def test_connection_is_closed_when_the_session_is_revoked(login_as, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    from contexts.identity.infrastructure.models import User
    from contexts.live.interface import consumers

    monkeypatch.setattr(consumers, "SESSION_RECHECK_SECONDS", 0.05)
    teacher, _ = login_as("mentor")
    student, s_user = login_as("student")
    room_id = teacher.post("/api/v1/live/rooms/", {"title": "Boucles"}, format="json").json()["id"]

    async def scenario() -> None:
        s = _ws(room_id, student)
        assert (await s.connect())[0]
        await s.receive_json_from()
        await s.receive_json_from()
        await sync_to_async(User.objects.filter(pk=s_user.pk).update)(status="disabled")
        out = await s.receive_output(timeout=2)
        assert out == {"type": "websocket.close", "code": 4001}

    async_to_sync(scenario)()


def test_connection_is_closed_when_the_access_token_expires(login_as, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    import time

    from shared.interface import ws_auth

    real = ws_auth.session_from_access_token

    def short_lived(raw: str | None):  # type: ignore[no-untyped-def]
        session = real(raw)
        return (session[0], int(time.time()) + 1, session[2]) if session else None

    monkeypatch.setattr(ws_auth, "session_from_access_token", short_lived)
    teacher, _ = login_as("mentor")
    student, _ = login_as("student")
    room_id = teacher.post("/api/v1/live/rooms/", {"title": "Boucles"}, format="json").json()["id"]

    async def scenario() -> None:
        s = _ws(room_id, student)
        assert (await s.connect())[0]
        await s.receive_json_from()
        await s.receive_json_from()
        assert await s.receive_output(timeout=3) == {"type": "websocket.close", "code": 4001}

    async_to_sync(scenario)()
