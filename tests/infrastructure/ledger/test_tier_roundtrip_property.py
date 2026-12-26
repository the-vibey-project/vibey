# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""vibey#1517 (part of #114): what the compressed tier gives back is what went in.

The domain of these properties is what the tier can be handed: events whose payload is a
JSON object, as the `jsonb` column it is read from holds. The archive form does not exist
yet (vibey#778), so nothing here covers it.
"""

import json
from dataclasses import replace
from datetime import UTC, datetime, timedelta, timezone
from uuid import UUID, uuid4

import pytest
from hypothesis import given
from hypothesis import strategies as st

from tests.fakes.ledger_tiers import LossyCodec
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.ledger_event import LedgerEvent
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.provenance import Provenance
from vibey.domain.engine.models.tier_config import TierConfig
from vibey.domain.engine.services.ledger import Ledger
from vibey.domain.engine.services.ledger_record import LedgerRecord
from vibey.infrastructure.engine.models.tier_record_error import TierRecordError
from vibey.infrastructure.engine.repositories.in_memory_ledger_tier_store import (
    InMemoryLedgerTierStore,
)
from vibey.infrastructure.engine.services.tier_manager import TierManager
from vibey.infrastructure.engine.services.zlib_codec import ZlibCodec

PROJECT = UUID("6f1c2a0e-0000-4000-8000-000000001517")

_json = st.recursive(
    st.none()
    | st.booleans()
    | st.integers()
    | st.floats(allow_nan=False, allow_infinity=False)
    | st.text(),
    lambda children: (
        st.lists(children, max_size=4) | st.dictionaries(st.text(), children, max_size=4)
    ),
    max_leaves=12,
)
_payloads = st.dictionaries(st.text(), _json, max_size=5)
# Whole minutes, as every real zone is today. An offset made of microseconds alone is read
# back as UTC by `datetime.fromisoformat`; a `timestamptz` column cannot produce one.
_offsets = st.integers(min_value=-23 * 60, max_value=23 * 60).map(
    lambda minutes: timezone(timedelta(minutes=minutes))
)


@st.composite
def _events(draw: st.DrawFn, seq: int) -> LedgerEvent:
    payload = draw(_payloads)
    return LedgerEvent(
        event_id=draw(st.uuids()),
        project_id=PROJECT,
        cycle=draw(st.integers(min_value=0, max_value=2**31 - 1)),
        phase=draw(st.sampled_from(Phase)),
        seq=seq,
        kind=draw(st.sampled_from(EventKind)),
        engine_id=draw(st.none() | st.sampled_from(EngineId)),
        job_id=draw(st.none() | st.uuids()),
        causation_id=draw(st.none() | st.uuids()),
        correlation_id=draw(st.uuids()),
        provenance=draw(st.sampled_from(Provenance)),
        produced_at=draw(st.datetimes(min_value=datetime(2, 1, 1), timezones=_offsets)),
        payload=payload,
        digest=Ledger.digest_event(payload),
    )


@st.composite
def _runs(draw: st.DrawFn) -> tuple[LedgerEvent, ...]:
    length = draw(st.integers(min_value=2, max_value=5))
    return tuple(draw(_events(seq)) for seq in range(1, length + 1))


def _bytes(event: LedgerEvent) -> bytes:
    fields = LedgerRecord.ledger_records().to_fields(event)
    return json.dumps(fields, sort_keys=True, separators=(",", ":")).encode("utf-8")


def _compressed(run: tuple[LedgerEvent, ...]) -> TierManager:
    """A manager whose store holds all of `run` but the newest event in the compressed tier."""
    store = InMemoryLedgerTierStore()
    for event in run:
        store.put_raw(event)
    manager = TierManager(store)
    manager.reconcile_tiers(PROJECT, TierConfig(standard_n=1, mid_tier_n=0))
    assert store.raw_events(PROJECT) == (run[-1],)
    return manager


@given(st.binary())
def test_the_codec_gives_back_the_bytes_it_was_handed(data: bytes) -> None:
    codec = ZlibCodec.default_codec()
    assert codec.decompress(codec.compress(data)) == data


@given(_runs())
def test_every_event_comes_back_from_the_compressed_tier_bit_for_bit(
    run: tuple[LedgerEvent, ...],
) -> None:
    manager = _compressed(run)
    for original in run:
        restored = manager.get_event(PROJECT, original.seq)
        assert restored is not None
        assert restored == original
        # Equal datetimes may name different offsets; the record must not.
        assert restored.produced_at.utcoffset() == original.produced_at.utcoffset()
        assert _bytes(restored) == _bytes(original)


@given(_runs())
def test_a_range_read_across_the_tiers_has_the_digest_of_the_originals(
    run: tuple[LedgerEvent, ...],
) -> None:
    restored = _compressed(run).get_range(PROJECT, 1, len(run))
    assert tuple(restored) == run
    assert Ledger.digest_range(restored) == Ledger.digest_range(run)


def test_a_copy_that_reads_back_changed_is_refused_and_the_raw_event_kept() -> None:
    payload = {"verdict": "red"}
    event = LedgerEvent(
        event_id=uuid4(),
        project_id=PROJECT,
        cycle=1,
        phase=Phase.BUILD,
        seq=1,
        kind=EventKind.TURN_COMPLETED,
        engine_id=None,
        job_id=None,
        causation_id=None,
        correlation_id=PROJECT,
        provenance=Provenance.AGENT,
        produced_at=datetime(2026, 1, 1, tzinfo=UTC),
        payload=payload,
        digest=Ledger.digest_event(payload),
    )
    newer = replace(event, event_id=uuid4(), seq=2)
    store = InMemoryLedgerTierStore()
    store.put_raw(event)
    store.put_raw(newer)
    manager = TierManager(store, codec=LossyCodec(b'"red"', b'"green"'))

    with pytest.raises(TierRecordError, match="failed verification"):
        manager.reconcile_tiers(PROJECT, TierConfig(standard_n=1, mid_tier_n=0))

    assert store.raw_events(PROJECT) == (event, newer)
