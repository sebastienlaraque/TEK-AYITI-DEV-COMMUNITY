from datetime import UTC, datetime
from uuid import uuid4

import pytest

from contexts.learning.domain.model import (
    MAX_DEPTH,
    ExerciseProgress,
    Folder,
    FolderTree,
    LeaderboardRow,
    ProgressState,
    clean_name,
    folder_counts,
    rank,
    summarize,
)
from shared.domain.actor import Actor
from shared.domain.errors import PermissionDenied, ValidationError


def folder(parent=None, owner=None):  # type: ignore[no-untyped-def]
    return Folder(id=uuid4(), name="F", parent_id=parent, owner_id=owner or uuid4())


def item(folder_id=None, best=None, attempts=0, started=False):  # type: ignore[no-untyped-def]
    return ExerciseProgress(exercise_id=uuid4(), title="E", difficulty="easy", status="published", is_active=True,
                            max_attempts=3, folder_id=folder_id, best_score=best, attempts=attempts, started=started)


def test_clean_name() -> None:
    assert clean_name("  Chapitre   1 ") == "Chapitre 1"
    with pytest.raises(ValidationError):
        clean_name("   ")


def test_tree_refuses_cycles_and_excess_depth() -> None:
    a = folder()
    b = folder(a.id)
    tree = FolderTree([a, b])
    with pytest.raises(ValidationError):
        tree.ensure_valid_parent(b.id, moving_id=a.id)  # a dans son propre enfant
    chain = [folder()]
    for _ in range(MAX_DEPTH - 1):
        chain.append(folder(chain[-1].id))
    with pytest.raises(ValidationError):
        FolderTree(chain).ensure_valid_parent(chain[-1].id)
    with pytest.raises(ValidationError):
        tree.ensure_valid_parent(uuid4())


def test_folder_edit_rights() -> None:
    owner = uuid4()
    f = folder(owner=owner)
    assert f.can_be_edited_by(Actor(owner, "mentor"))
    assert f.can_be_edited_by(Actor(uuid4(), "admin"))
    with pytest.raises(PermissionDenied):
        f.ensure_editable_by(Actor(uuid4(), "mentor"))
    assert not f.can_be_edited_by(Actor(owner, "student"))


def test_progress_states_and_summary() -> None:
    items = [item(best=100, attempts=1), item(best=40, attempts=2), item(started=True), item()]
    assert [i.state for i in items] == [ProgressState.DONE, ProgressState.IN_PROGRESS, ProgressState.IN_PROGRESS,
                                        ProgressState.TODO]
    s = summarize(items)
    assert (s.total, s.done, s.in_progress, s.points, s.average_best, s.percent) == (4, 1, 2, 140, 70.0, 25)
    assert summarize([]).percent == 0


def test_folder_counts_include_subfolders() -> None:
    a = folder()
    b = folder(a.id)
    counts = folder_counts(FolderTree([a, b]), [item(a.id, best=100), item(b.id, best=100), item(b.id)])
    assert counts[a.id] == (2, 3) and counts[b.id] == (1, 2)


def test_rank_shares_positions_on_ties() -> None:
    def row(name, points, done):  # type: ignore[no-untyped-def]
        return LeaderboardRow(student_id=uuid4(), full_name=name, group_name="", points=points, done=done, attempted=done,
                              last_submission_at=datetime(2026, 1, 1, tzinfo=UTC))
    out = rank([row("B", 100, 1), row("A", 200, 2), row("C", 100, 1), row("D", 50, 0)])
    assert [(r.full_name, r.rank) for r in out] == [("A", 1), ("B", 2), ("C", 2), ("D", 4)]
