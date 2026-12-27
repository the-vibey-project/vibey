# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""A sealed ledger segment: range, codec and a digest that can be re-checked (vibey#114)."""

import dataclasses
import hashlib
from uuid import UUID

import pytest

from vibey.domain.engine.models.ledger_segment_conflict import LedgerSegmentConflict
from vibey.domain.engine.models.vibey_error import VibeyError
from vibey.domain.engine.services.interfaces.ledger_segment_interface import LedgerSegmentInterface
from vibey.domain.engine.services.ledger_segment import LedgerSegment

PROJECT = UUID("6f1c2a0e-0000-4000-8000-000000000114")


def _segment(first_seq: int = 1, last_seq: int = 3, data: bytes = b"sealed") -> LedgerSegment:
    return LedgerSegment.seal(
        project_id=PROJECT, first_seq=first_seq, last_seq=last_seq, codec="jsonl+zlib", data=data
    )


def test_a_segment_is_its_declared_seam() -> None:
    assert isinstance(_segment(), LedgerSegmentInterface)


def test_sealing_records_the_sha256_of_the_stored_bytes() -> None:
    segment = _segment()
    assert segment.digest == hashlib.sha256(b"sealed").hexdigest()
    assert segment.intact is True
    assert segment.record_count == 3


def test_a_segment_whose_bytes_changed_is_not_intact() -> None:
    assert dataclasses.replace(_segment(), data=b"rotted").intact is False


@pytest.mark.parametrize(("first", "last"), [(0, 1), (5, 4)])
def test_a_range_below_one_or_running_backwards_is_refused(first: int, last: int) -> None:
    with pytest.raises(ValueError, match="first_seq >= 1"):
        _segment(first, last)


def test_a_segment_names_its_codec() -> None:
    with pytest.raises(ValueError, match="names its codec"):
        LedgerSegment.seal(project_id=PROJECT, first_seq=1, last_seq=1, codec="", data=b"x")


def test_overlap_is_inclusive_at_both_ends() -> None:
    segment = _segment(3, 5)
    assert segment.overlaps(5, 9)
    assert segment.overlaps(1, 3)
    assert segment.overlaps(4, 4)
    assert not segment.overlaps(6, 9)
    assert not segment.overlaps(1, 2)


def test_the_same_seal_is_a_replay_and_a_different_one_is_not() -> None:
    assert _segment().same_seal(_segment())
    assert not _segment().same_seal(_segment(data=b"other"))
    assert not _segment().same_seal(_segment(1, 4))


def test_the_conflict_names_the_project_and_the_range() -> None:
    conflict = LedgerSegmentConflict(PROJECT, 1, 3)
    assert f"{PROJECT}:1-3" in str(conflict)
    assert "never replaced" in str(conflict)
    assert (conflict.first_seq, conflict.last_seq) == (1, 3)
    assert isinstance(conflict, VibeyError)
