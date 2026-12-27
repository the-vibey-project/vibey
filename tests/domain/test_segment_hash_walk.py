# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The hash walk over sealed segments: ADR-0122 decision 7, one test per failure (vibey#114)."""

import dataclasses
from uuid import uuid4

from tests.infrastructure.orm.test_tiered_event_merger import CODEC, PROJECT, _event
from vibey.domain.engine.models.segment_walk_finding_kind import SegmentWalkFindingKind as Kind
from vibey.domain.engine.services.interfaces.segment_hash_walk_interface import (
    SegmentHashWalkInterface,
)
from vibey.domain.engine.services.ledger_chain import LedgerChain
from vibey.domain.engine.services.ledger_segment import LedgerSegment
from vibey.domain.engine.services.segment_hash_walk import SegmentHashWalk

EVENTS = tuple(_event(seq) for seq in range(1, 9))
FIRST = CODEC.seal(PROJECT, EVENTS[:3])
assert FIRST.manifest is not None
SECOND = CODEC.seal(PROJECT, EVENTS[3:6], prev_link=FIRST.manifest.end_link)
WALK = SegmentHashWalk()


def _kinds(*segments: LedgerSegment, raw_tail=()) -> set[Kind]:  # type: ignore[no-untyped-def]
    return {f.kind for f in WALK.walk(PROJECT, segments, raw_tail=raw_tail).findings}


def _with(segment: LedgerSegment, **changes: object) -> LedgerSegment:
    assert segment.manifest is not None
    return dataclasses.replace(segment, manifest=dataclasses.replace(segment.manifest, **changes))


def test_sealed_segments_and_their_raw_tail_walk_clean() -> None:
    walk = WALK.walk(PROJECT, (SECOND, FIRST), raw_tail=EVENTS)

    assert isinstance(WALK, SegmentHashWalkInterface)
    assert walk.ok and walk.last_seq == 6
    assert SECOND.manifest is not None
    assert SECOND.manifest.end_link == LedgerChain().verify(PROJECT, EVENTS[:6]).head


def test_no_segments_leaves_the_whole_ledger_as_the_tail() -> None:
    assert WALK.walk(PROJECT, (), raw_tail=EVENTS).ok
    assert _kinds(raw_tail=EVENTS[1:]) == {Kind.RAW_TAIL}


def test_each_broken_segment_is_named() -> None:
    assert _kinds(dataclasses.replace(FIRST, data=b"rotted")) == {Kind.STORED_BYTES}
    assert _kinds(SECOND) == {Kind.RANGE_GAP, Kind.LINK_MISMATCH}
    assert _kinds(FIRST, _with(SECOND, prev_link="f" * 64)) == {Kind.LINK_MISMATCH}
    assert _kinds(_with(FIRST, chain_scheme="other/v9")) == {Kind.CHAIN_SCHEME}
    assert _kinds(_with(FIRST, event_digests=((1, "d" * 64),))) == {Kind.MANIFEST_RANGE}
    foreign = dataclasses.replace(FIRST, project_id=uuid4())
    assert _kinds(foreign) == {Kind.FOREIGN_PROJECT}


def test_a_segment_without_a_manifest_fails_and_stops_the_link_checks() -> None:
    bare = dataclasses.replace(FIRST, manifest=None)

    assert _kinds(bare, raw_tail=EVENTS[3:]) == {Kind.NO_MANIFEST}
    assert _kinds(bare, SECOND) == {Kind.NO_MANIFEST}


def test_a_gap_or_a_changed_row_in_the_raw_tail_is_found() -> None:
    changed = dataclasses.replace(EVENTS[3], payload={"changed": True})

    assert _kinds(FIRST, raw_tail=EVENTS[4:]) == {Kind.RAW_TAIL}
    assert _kinds(FIRST, raw_tail=(changed,)) == {Kind.RAW_TAIL}


def test_a_window_sealed_mid_history_without_its_link_has_no_manifest() -> None:
    assert CODEC.seal(PROJECT, EVENTS[3:6]).manifest is None
