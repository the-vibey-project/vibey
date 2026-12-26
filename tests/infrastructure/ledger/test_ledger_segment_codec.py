# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The jsonl+zlib segment codec (vibey#778): bit-for-bit, and refusing what it cannot vouch for."""

import dataclasses
import zlib
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID, uuid4

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.ledger_event import LedgerEvent
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.provenance import Provenance
from vibey.domain.engine.models.unrecognized_event_kind import UnrecognizedEventKind
from vibey.domain.engine.services.ledger import Ledger
from vibey.domain.engine.services.ledger_segment import LedgerSegment
from vibey.infrastructure.engine.models.event_row_mapper import EventRowMapper
from vibey.infrastructure.engine.models.tier_record_error import TierRecordError
from vibey.infrastructure.engine.services.interfaces.ledger_segment_codec_interface import (
    LedgerSegmentCodecInterface,
)
from vibey.infrastructure.engine.services.ledger_lines import LedgerLines
from vibey.infrastructure.engine.services.ledger_segment_codec import LedgerSegmentCodec

PROJECT = UUID("6f1c2a0e-0000-4000-8000-000000000114")
T0 = datetime(2026, 9, 22, 12, 0, tzinfo=UTC)
PAYLOADS = st.dictionaries(
    st.text(max_size=8),
    st.one_of(
        st.none(),
        st.booleans(),
        st.integers(),
        st.floats(allow_nan=False, allow_infinity=False),
        st.text(max_size=20),
    ),
    max_size=4,
)
CODEC = LedgerSegmentCodec.segment_codec()


def _event(
    seq: int,
    payload: dict[str, object],
    *,
    kind: EventKind | UnrecognizedEventKind = EventKind.TURN_COMPLETED,
    job_id: UUID | None = None,
    causation_id: UUID | None = None,
) -> LedgerEvent:
    return LedgerEvent(
        event_id=uuid4(),
        project_id=PROJECT,
        cycle=1,
        phase=Phase.BUILD,
        seq=seq,
        kind=kind,
        engine_id=None,
        job_id=job_id,
        causation_id=causation_id,
        correlation_id=PROJECT,
        provenance=Provenance.AGENT,
        produced_at=T0 + timedelta(seconds=seq),
        payload=payload,
        digest=Ledger.digest_event(payload),
    )


def _read_back(segment: LedgerSegment) -> tuple[LedgerEvent, ...]:
    mapper = EventRowMapper()
    return tuple(mapper.to_event(row) for row in CODEC.open(PROJECT, segment))


def test_the_codec_is_its_declared_seam() -> None:
    assert isinstance(CODEC, LedgerSegmentCodecInterface)
    assert CODEC.name == "jsonl+zlib"


@settings(deadline=None)
@given(st.lists(PAYLOADS, min_size=1, max_size=30))
def test_a_sealed_ledger_opens_back_bit_for_bit(payloads: list[dict[str, object]]) -> None:
    events = tuple(_event(seq, p) for seq, p in enumerate(payloads, start=1))

    segment = CODEC.seal(PROJECT, tuple(reversed(events)))
    back = _read_back(segment)

    lines = LedgerLines.ledger_lines()
    assert back == events
    assert [lines.encode(e) for e in back] == [lines.encode(e) for e in events]
    assert segment.intact
    assert (segment.first_seq, segment.last_seq) == (1, len(events))


def test_the_plaintext_is_the_handoff_ledger_format(tmp_path: Path) -> None:
    events = tuple(_event(seq, {"n": seq}) for seq in (1, 2, 3))

    LedgerLines.write_full_ledger(events, tmp_path / "ledger.jsonl")

    sealed = CODEC.seal(PROJECT, events)
    assert zlib.decompress(sealed.data) == (tmp_path / "ledger.jsonl").read_bytes()


def test_a_kind_this_vibey_does_not_know_reads_back_unrecognized() -> None:
    event = _event(1, {}, kind=Ledger.event_kind_parser().parse("FutureKindX"))

    (back,) = _read_back(CODEC.seal(PROJECT, (event,)))

    assert isinstance(back.kind, UnrecognizedEventKind)
    assert back.kind.value == "FutureKindX"


def test_job_and_causation_ids_survive() -> None:
    job_id, causation_id = uuid4(), uuid4()

    (back,) = _read_back(
        CODEC.seal(PROJECT, (_event(1, {}, job_id=job_id, causation_id=causation_id),))
    )

    assert (back.job_id, back.causation_id) == (job_id, causation_id)


@pytest.mark.parametrize(
    "events",
    [
        (),
        (dataclasses.replace(_event(1, {}), project_id=uuid4()),),
        (_event(1, {}), _event(3, {})),
    ],
    ids=["empty", "foreign", "gapped"],
)
def test_seal_refuses_an_empty_foreign_or_gapped_run(events: tuple[LedgerEvent, ...]) -> None:
    with pytest.raises(ValueError):
        CODEC.seal(PROJECT, events)


def test_an_unknown_codec_name_is_refused() -> None:
    segment = dataclasses.replace(CODEC.seal(PROJECT, (_event(1, {}),)), codec="zstd-19")

    with pytest.raises(TierRecordError, match="does not know"):
        CODEC.open(PROJECT, segment)


def test_another_projects_or_rotted_segment_is_refused() -> None:
    segment = CODEC.seal(PROJECT, (_event(1, {}),))
    rotted = dataclasses.replace(segment, data=segment.data + b"x")

    for project_id, candidate in ((uuid4(), segment), (PROJECT, rotted)):
        with pytest.raises(TierRecordError, match="digest or identity"):
            CODEC.open(project_id, candidate)


def _sealed(data: bytes, *, last_seq: int = 1) -> LedgerSegment:
    return LedgerSegment.seal(
        project_id=PROJECT, first_seq=1, last_seq=last_seq, codec="jsonl+zlib", data=data
    )


@pytest.mark.parametrize(
    "data",
    [
        b"not zlib",
        zlib.compress(b'["x"]\n'),
        zlib.compress(b'{"a": 1}\n'),
        zlib.compress(b'{"a": NaN}\n'),
    ],
    ids=["not-zlib", "not-an-object", "not-a-record", "nan"],
)
def test_bytes_that_are_not_record_lines_are_refused(data: bytes) -> None:
    with pytest.raises(TierRecordError, match="invalid ledger segment"):
        CODEC.open(PROJECT, _sealed(data))


def test_lines_that_do_not_match_the_segment_range_are_refused() -> None:
    sealed = CODEC.seal(PROJECT, tuple(_event(seq, {}) for seq in (1, 2, 3)))

    with pytest.raises(TierRecordError, match="identity mismatch"):
        CODEC.open(PROJECT, _sealed(sealed.data, last_seq=4))


def test_lines_of_another_project_are_refused() -> None:
    other = uuid4()
    foreign = CODEC.seal(other, (dataclasses.replace(_event(1, {}), project_id=other),))

    with pytest.raises(TierRecordError, match="identity mismatch"):
        CODEC.open(PROJECT, _sealed(foreign.data))
