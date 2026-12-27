# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Sealing a window copies and reads it back (vibey#114), with no database."""

from uuid import UUID

import pytest

from tests.fakes.ledger_segments import FaultableLedgerSegmentStore
from tests.infrastructure.orm.test_tiered_event_merger import CODEC, PROJECT, _event
from vibey.domain.engine.models.ledger_event import LedgerEvent
from vibey.domain.engine.services.interfaces.ledger_segment_interface import LedgerSegmentInterface
from vibey.infrastructure.engine.models.tier_record_error import TierRecordError
from vibey.infrastructure.engine.services.interfaces.ledger_window_sealer_interface import (
    LedgerWindowSealerInterface,
)
from vibey.infrastructure.engine.services.ledger_window_sealer import LedgerWindowSealer

EVENTS = tuple(_event(seq) for seq in range(1, 5))


class _Rows:
    def __init__(self, events: tuple[LedgerEvent, ...]) -> None:
        self._events = events

    async def range(
        self, project_id: UUID, *, from_seq: int, to_seq: int
    ) -> tuple[LedgerEvent, ...]:
        return tuple(e for e in self._events if from_seq <= e.seq <= to_seq)


class _ForgetsWhatItStored(FaultableLedgerSegmentStore):
    async def segments(
        self, project_id: UUID, *, from_seq: int, to_seq: int
    ) -> tuple[LedgerSegmentInterface, ...]:
        return ()


async def test_a_sealed_window_is_stored_and_a_replay_stores_nothing_more() -> None:
    store = FaultableLedgerSegmentStore()
    sealer = LedgerWindowSealer(_Rows(EVENTS), store)

    first = await sealer.seal(PROJECT, first_seq=1, last_seq=3)
    again = await sealer.seal(PROJECT, first_seq=1, last_seq=3)

    assert isinstance(sealer, LedgerWindowSealerInterface)
    assert first == again == CODEC.seal(PROJECT, EVENTS[:3])
    assert await store.segments_for_project(PROJECT) == (first,)


async def test_a_window_with_a_missing_row_is_never_sealed_short() -> None:
    store = FaultableLedgerSegmentStore()
    sealer = LedgerWindowSealer(_Rows(EVENTS[:2] + EVENTS[3:]), store)

    with pytest.raises(TierRecordError, match="not whole"):
        await sealer.seal(PROJECT, first_seq=1, last_seq=4)

    assert await store.segments_for_project(PROJECT) == ()


async def test_a_segment_that_does_not_read_back_is_an_error() -> None:
    sealer = LedgerWindowSealer(_Rows(EVENTS), _ForgetsWhatItStored())

    with pytest.raises(TierRecordError, match="did not read back"):
        await sealer.seal(PROJECT, first_seq=1, last_seq=4)
