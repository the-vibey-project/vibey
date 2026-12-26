# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The tiered read is the untiered read (vibey#779): raw rows win, segments fill the gaps."""

import dataclasses
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.ledger_event import LedgerEvent
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.provenance import Provenance
from vibey.domain.engine.services.interfaces.ledger_segment_interface import LedgerSegmentInterface
from vibey.domain.engine.services.ledger import Ledger
from vibey.domain.engine.services.ledger_ref import LedgerRef
from vibey.domain.engine.services.noloss import Noloss
from vibey.infrastructure.engine.models.event_row_mapper import EventRowMapper
from vibey.infrastructure.engine.models.tier_record_error import TierRecordError
from vibey.infrastructure.engine.services.interfaces.tiered_event_merger_interface import (
    TieredEventMergerInterface,
)
from vibey.infrastructure.engine.services.ledger_segment_codec import LedgerSegmentCodec
from vibey.infrastructure.engine.services.tiered_event_merger import TieredEventMerger

PROJECT = UUID("6f1c2a0e-0000-4000-8000-000000000114")
T0 = datetime(2026, 9, 22, 12, 0, tzinfo=UTC)
CODEC = LedgerSegmentCodec.segment_codec()
MAPPER = EventRowMapper()
MERGER = TieredEventMerger(MAPPER)
PAYLOADS = st.dictionaries(
    st.text(max_size=8),
    st.one_of(st.none(), st.booleans(), st.integers(), st.text(max_size=20)),
    max_size=3,
)


def _event(seq: int, payload: dict[str, object] | None = None) -> LedgerEvent:
    body: dict[str, object] = {"n": seq} if payload is None else payload
    return LedgerEvent(
        event_id=uuid4(),
        project_id=PROJECT,
        cycle=1,
        phase=Phase.BUILD,
        seq=seq,
        kind=EventKind.TURN_COMPLETED,
        engine_id=None,
        job_id=None,
        causation_id=None,
        correlation_id=PROJECT,
        provenance=Provenance.AGENT,
        produced_at=T0 + timedelta(seconds=seq),
        payload=body,
        digest=Ledger.digest_event(body),
    )


@st.composite
def ledgers(draw: st.DrawFn) -> list[LedgerEvent]:
    payloads = draw(st.lists(PAYLOADS, min_size=1, max_size=12))
    return [_event(seq, payload) for seq, payload in enumerate(payloads, start=1)]


class CountingCodec(LedgerSegmentCodec):
    """The real codec, counting which segments are opened."""

    def __init__(self) -> None:
        super().__init__()
        self.opened: list[tuple[int, int]] = []

    def open(self, project_id: UUID, segment: LedgerSegmentInterface) -> tuple[dict[str, Any], ...]:
        self.opened.append((segment.first_seq, segment.last_seq))
        return super().open(project_id, segment)


def _merge(
    merger: TieredEventMergerInterface,
    raw: Sequence[LedgerEvent],
    segments: Sequence[LedgerSegmentInterface],
    from_seq: int,
    to_seq: int,
) -> tuple[LedgerEvent, ...]:
    return merger.merge(PROJECT, raw, segments, from_seq=from_seq, to_seq=to_seq)


def test_the_merger_is_its_declared_seam() -> None:
    assert isinstance(MERGER, TieredEventMergerInterface)


@settings(deadline=None)
@given(events=ledgers(), data=st.data())
def test_a_tiered_read_is_the_untiered_read(events: list[LedgerEvent], data: st.DataObject) -> None:
    n = len(events)
    sealed_through = data.draw(st.integers(0, n))
    raw_from = data.draw(st.integers(1, sealed_through + 1))
    size = data.draw(st.integers(1, 8))
    from_seq = data.draw(st.integers(1, n))
    to_seq = data.draw(st.integers(from_seq, n))
    segments = [
        CODEC.seal(PROJECT, events[i : min(i + size, sealed_through)])
        for i in range(0, sealed_through, size)
    ]
    expected = events[from_seq - 1 : to_seq]

    merged = _merge(MERGER, events[raw_from - 1 :], segments, from_seq, to_seq)

    assert list(merged) == expected
    ref = LedgerRef(
        uri="tiered",
        from_seq=from_seq,
        to_seq=to_seq,
        event_count=len(expected),
        digest=Ledger.digest_range(expected),
    )
    assert Noloss._check_r6_range(merged, ref) == ()


def test_raw_rows_that_cover_the_range_open_no_segment() -> None:
    events = [_event(seq) for seq in range(1, 7)]
    codec = CountingCodec()

    _merge(TieredEventMerger(MAPPER, codec=codec), events, [CODEC.seal(PROJECT, events[:3])], 1, 6)

    assert codec.opened == []


def test_a_segment_outside_the_range_is_never_opened() -> None:
    events = [_event(seq) for seq in range(1, 13)]
    codec = CountingCodec()

    _merge(
        TieredEventMerger(MAPPER, codec=codec), events[3:], [CODEC.seal(PROJECT, events[9:])], 4, 6
    )

    assert codec.opened == []


def test_a_partly_raw_segment_fills_only_the_missing_seqs() -> None:
    events = [_event(seq) for seq in range(1, 7)]
    codec = CountingCodec()
    raw = events[2:]

    merged = _merge(
        TieredEventMerger(MAPPER, codec=codec), raw, [CODEC.seal(PROJECT, events[:5])], 2, 6
    )

    assert [event.seq for event in merged] == [2, 3, 4, 5, 6]
    assert merged[0] == events[1]
    assert all(got is held for got, held in zip(merged[1:], raw, strict=True))
    assert codec.opened == [(1, 5)]


def test_raw_wins_over_a_segment_copy_of_the_same_seq() -> None:
    events = [_event(1), _event(2)]
    newer = dataclasses.replace(events[1], payload={"raw": True})

    merged = _merge(MERGER, [newer], [CODEC.seal(PROJECT, events)], 1, 2)

    assert merged == (events[0], newer)


def test_a_damaged_segment_is_loud_when_needed_and_unopened_when_not() -> None:
    events = [_event(seq) for seq in range(1, 5)]
    damaged = dataclasses.replace(CODEC.seal(PROJECT, events[:2]), data=b"rotted")

    with pytest.raises(TierRecordError):
        _merge(MERGER, events[2:], [damaged], 1, 4)
    assert _merge(MERGER, events[2:], [damaged], 3, 4) == tuple(events[2:])


def test_the_whole_project_bound_is_the_largest_bigint() -> None:
    events = [_event(seq) for seq in range(1, 4)]

    assert TieredEventMerger.LAST_SEQ == 9223372036854775807
    merged = _merge(MERGER, [], [CODEC.seal(PROJECT, events)], 1, TieredEventMerger.LAST_SEQ)
    assert merged == tuple(events)
