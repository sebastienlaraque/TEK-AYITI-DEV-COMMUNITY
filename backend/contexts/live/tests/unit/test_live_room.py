from uuid import uuid4

import pytest

from contexts.live.application.use_cases import LiveCoding, Who
from contexts.live.domain.model import MAX_CODE_CHARS, NotWriter, RoomClosed
from contexts.live.infrastructure.store import InMemoryRoomStore
from shared.application.testing import FakeClock
from shared.domain.actor import Actor
from shared.domain.errors import Conflict, NotFound, PermissionDenied, ValidationError

mentor = Who(Actor(uuid4(), "mentor"), "Prof Jean")
ana = Who(Actor(uuid4(), "student"), "Ana")
ben = Who(Actor(uuid4(), "student"), "Ben")
admin = Who(Actor(uuid4(), "admin"), "Admin")
mentor2 = Who(Actor(uuid4(), "mentor"), "Prof Marie")


@pytest.fixture
def live() -> LiveCoding:
    return LiveCoding(InMemoryRoomStore(), FakeClock())


def test_only_staff_opens_a_room(live: LiveCoding) -> None:
    with pytest.raises(PermissionDenied):
        live.start(ana, "Boucles")
    with pytest.raises(ValidationError):
        live.start(mentor, "   ")
    room = live.start(mentor, "  Boucles   for ")
    assert room.title == "Boucles for" and room.writer_id == mentor.actor.id
    assert [r.id for r in live.list_open()] == [room.id]


def test_host_writes_and_everyone_sees_the_code(live: LiveCoding) -> None:
    room = live.start(mentor, "Boucles")
    state = live.join(ana, room.id)
    assert [v["name"] for v in state["viewers"]] == ["Ana"]
    assert live.edit(mentor, room.id, "print(1)", 0) == 1
    with pytest.raises(NotWriter):
        live.edit(ana, room.id, "hack", 1)
    with pytest.raises(Conflict):
        live.edit(mentor, room.id, "print(2)", 0)  # version périmée
    with pytest.raises(ValidationError):
        live.edit(mentor, room.id, "x" * (MAX_CODE_CHARS + 1), 1)
    assert live.join(ben, room.id)["code"] == "print(1)"


def test_pen_passes_to_a_participant_and_comes_back(live: LiveCoding) -> None:
    room = live.start(mentor, "Boucles")
    live.join(ana, room.id)
    with pytest.raises(PermissionDenied):
        live.pass_to(ana, room.id, ana.actor.id)  # seul l'hôte passe la main
    with pytest.raises(ValidationError):
        live.pass_to(mentor, room.id, ben.actor.id)  # Ben n'est pas dans la salle
    assert live.pass_to(mentor, room.id, ana.actor.id)["writer_id"] == str(ana.actor.id)
    live.edit(ana, room.id, "print('Ana')", 0)
    with pytest.raises(NotWriter):
        live.edit(mentor, room.id, "x", 1)
    assert live.release(ana, room.id)["writer_id"] == str(mentor.actor.id)
    with pytest.raises(NotWriter):
        live.release(ana, room.id)


def test_writer_leaving_gives_the_pen_back_to_the_host(live: LiveCoding) -> None:
    room = live.start(mentor, "Boucles")
    live.join(ana, room.id)
    live.join(ana, room.id)  # deuxième onglet
    live.pass_to(mentor, room.id, ana.actor.id)
    state = live.leave(ana, room.id)
    assert state is not None and state["writer_id"] == str(ana.actor.id)  # un onglet reste ouvert
    state = live.leave(ana, room.id)
    assert state is not None and state["writer_id"] == str(mentor.actor.id) and state["viewers"] == []


def test_only_writer_publishes_a_run_and_output_is_capped(live: LiveCoding) -> None:
    room = live.start(mentor, "Boucles")
    live.join(ana, room.id)
    with pytest.raises(NotWriter):
        live.publish_run(ana, room.id, "x", True)
    run = live.publish_run(mentor, room.id, "y" * 50_000, False)
    assert run["ok"] is False and len(run["output"]) == 20_000
    assert live.join(ben, room.id)["last_run"]["by"] == str(mentor.actor.id)


def test_host_or_admin_closes_the_room(live: LiveCoding) -> None:
    room = live.start(mentor, "Boucles")
    with pytest.raises(PermissionDenied):
        live.close(ana, room.id)
    live.close(admin, room.id)
    with pytest.raises(NotFound):
        live.join(ana, room.id)
    assert live.list_open() == []
    assert live.leave(ana, room.id) is None


def test_closed_room_refuses_changes() -> None:
    from contexts.live.domain.model import LiveRoom, Participant

    room = LiveRoom.start(uuid4(), mentor.actor, "Prof", "T", FakeClock().now())
    room.close(mentor.actor)
    with pytest.raises(RoomClosed):
        room.join(Participant(ana.actor.id, "Ana", "student"))


def test_any_teacher_or_admin_can_hand_over_the_pen(live: LiveCoding) -> None:
    room = live.start(mentor, "Boucles")
    for who in (ana, mentor2, admin):
        live.join(who, room.id)
    assert live.pass_to(mentor2, room.id, ana.actor.id)["writer_id"] == str(ana.actor.id)
    assert live.pass_to(admin, room.id, admin.actor.id)["writer_id"] == str(admin.actor.id)
    live.edit(admin, room.id, "print('admin')", 0)
    with pytest.raises(PermissionDenied):
        live.pass_to(ana, room.id, ana.actor.id)
    with pytest.raises(PermissionDenied):
        live.close(mentor2, room.id)  # fermer reste réservé à l'hôte et aux administrateurs
