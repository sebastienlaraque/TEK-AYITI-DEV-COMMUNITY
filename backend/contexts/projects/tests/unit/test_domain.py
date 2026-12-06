from uuid import uuid4

import pytest

from contexts.projects.domain.model import Project, ProjectStatus, clean_tech, clean_url
from shared.domain.actor import Actor
from shared.domain.errors import Conflict, NotFound, PermissionDenied, ValidationError


def make(owner=None):  # type: ignore[no-untyped-def]
    p = Project(id=uuid4(), owner_id=owner or uuid4(), title="", summary="")
    p.apply(title="Calculatrice", summary="Une calculatrice en Python.", description="", repo_url="https://github.com/x/y",
            demo_url="", tech=["Python"])
    return p


@pytest.mark.parametrize("url", ["javascript:alert(1)", "data:text/html,x", "ftp://x.org", "https://exa mple.com",
                                 "http://"])
def test_clean_url_rejects_dangerous_links(url: str) -> None:
    with pytest.raises(ValidationError):
        clean_url(url, "repo_url")


def test_clean_url_and_tech() -> None:
    assert clean_url(" https://github.com/a/b ", "x") == "https://github.com/a/b"
    assert clean_url("", "x") == ""
    assert clean_tech(["Python", "python", "Django", "<b>"]) == ["Python", "Django", "b"]
    with pytest.raises(ValidationError):
        clean_tech([f"t{i}" for i in range(9)])


def test_visibility_and_rights() -> None:
    owner = uuid4()
    p = make(owner)
    stranger = Actor(uuid4(), "student")
    with pytest.raises(NotFound):
        p.ensure_visible_to(stranger)  # brouillon
    p.publish(Actor(owner, "student"), True)
    assert p.status is ProjectStatus.PUBLISHED and p.visible_to(stranger)
    p.hidden = True
    assert not p.visible_to(stranger) and p.visible_to(Actor(uuid4(), "mentor"))
    with pytest.raises(Conflict):
        p.ensure_accepts_feedback()
    with pytest.raises(PermissionDenied):
        p.ensure_editable_by(stranger)
    with pytest.raises(ValidationError):
        p.apply(title="ab", summary="Résumé assez long", description="", repo_url=None, demo_url=None, tech=[])
