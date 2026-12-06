from uuid import uuid4

import pytest

from contexts.community.domain.model import (
    ExerciseInfo,
    Message,
    Reply,
    Topic,
    clean_tags,
    clean_text,
    conversation_student,
    is_unread_for,
)
from shared.domain.actor import Actor
from shared.domain.errors import Conflict, PermissionDenied, ValidationError


def test_clean_text_strips_control_chars_and_checks_length() -> None:
    assert clean_text(" a\x00b\x07 ", field_name="x", max_len=10) == "ab"
    with pytest.raises(ValidationError):
        clean_text(" \x00 ", field_name="x", max_len=10)
    with pytest.raises(ValidationError):
        clean_text("abcdef", field_name="x", max_len=3)


def test_clean_tags() -> None:
    assert clean_tags(["Python", "python", " <b>Django</b> ", ""]) == ["python", "bdjangob"]
    with pytest.raises(ValidationError):
        clean_tags([f"t{i}" for i in range(6)])


def test_conversation_access_rules() -> None:
    author, student = uuid4(), uuid4()
    ex = ExerciseInfo(id=uuid4(), title="E", author_id=author, status="published")
    assert conversation_student(Actor(student, "student"), ex, None) == student
    with pytest.raises(PermissionDenied):
        conversation_student(Actor(student, "student"), ex, uuid4())
    with pytest.raises(PermissionDenied):
        conversation_student(Actor(student, "student"), ExerciseInfo(ex.id, "E", author, "draft"), None)
    assert conversation_student(Actor(author, "mentor"), ex, student) == student
    with pytest.raises(PermissionDenied):
        conversation_student(Actor(uuid4(), "mentor"), ex, student)
    with pytest.raises(ValidationError):
        conversation_student(Actor(uuid4(), "admin"), ex, None)


def test_unread_depends_on_side() -> None:
    from datetime import UTC, datetime
    student, teacher = uuid4(), uuid4()
    from_teacher = Message(uuid4(), uuid4(), student, teacher, "x", datetime.now(UTC))
    from_student = Message(uuid4(), uuid4(), student, student, "x", datetime.now(UTC))
    assert is_unread_for(Actor(student, "student"), from_teacher)
    assert not is_unread_for(Actor(student, "student"), from_student)
    assert is_unread_for(Actor(teacher, "mentor"), from_student)
    assert not is_unread_for(Actor(teacher, "mentor"), from_teacher)


def test_topic_rules() -> None:
    author = uuid4()
    t = Topic(id=uuid4(), author_id=author, title="Titre", body="b")
    student = Actor(uuid4(), "student")
    t.locked = True
    with pytest.raises(Conflict):
        t.ensure_accepts_replies(student)
    t.ensure_accepts_replies(Actor(uuid4(), "mentor"))
    t.hidden = True
    with pytest.raises(PermissionDenied):
        t.ensure_visible_to(student)
    t.ensure_visible_to(Actor(author, "student"))
    with pytest.raises(PermissionDenied):
        t.mark_solution(student, None)
    with pytest.raises(ValidationError):
        t.mark_solution(Actor(author, "student"), Reply(uuid4(), uuid4(), uuid4(), "x"))
    with pytest.raises(PermissionDenied):
        Reply(uuid4(), t.id, uuid4(), "x").ensure_editable_by(student)


def test_community_rules() -> None:
    from contexts.community.domain.model import Community, CommunityVisibility, slugify
    assert slugify("Équipe pédagogique L1 !") == "equipe-pedagogique-l1" and slugify("***") == "communaute"
    admin, student = Actor(uuid4(), "admin"), Actor(uuid4(), "student")
    c = Community(id=uuid4(), name="Classe", slug="classe", description="", visibility=CommunityVisibility.CLOSED,
                  created_by=admin.id)
    assert not c.can_read(student, False) and c.can_read(student, True) and c.can_read(Actor(uuid4(), "mentor"), False)
    with pytest.raises(PermissionDenied):
        c.ensure_joinable()
    with pytest.raises(PermissionDenied):
        c.ensure_can_post(student, False)
    with pytest.raises(PermissionDenied):
        c.ensure_managed_by(Actor(uuid4(), "mentor"))
    c.archived = True
    with pytest.raises(Conflict):
        c.ensure_can_post(student, True)
    with pytest.raises(ValidationError):
        Community.clean("ab", "")
