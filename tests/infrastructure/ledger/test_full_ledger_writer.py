# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
import dataclasses
import json
from datetime import UTC, datetime
from enum import StrEnum
from pathlib import Path
from uuid import uuid4

import pytest

from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.invalid_ledger_record import InvalidLedgerRecord
from vibey.domain.engine.models.ledger_event import LedgerEvent
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.provenance import Provenance
from vibey.domain.engine.models.unrecognized_event_kind import UnrecognizedEventKind
from vibey.domain.engine.services.ledger import Ledger
from vibey.infrastructure.engine.services.interfaces.ledger_lines_interface import (
    LedgerLinesInterface,
)
from vibey.infrastructure.engine.services.ledger_lines import LedgerLines

PROJECT_ID = uuid4()
NOW = datetime(2026, 1, 1, tzinfo=UTC)


def _event(seq: int, payload: dict[str, object] | None = None) -> LedgerEvent:
    payload = payload or {"prompt_digest": "x"}
    return LedgerEvent(
        event_id=uuid4(),
        project_id=PROJECT_ID,
        cycle=1,
        phase=Phase.BUILD,
        seq=seq,
        kind=EventKind.TURN_REQUESTED,
        engine_id=None,
        job_id=None,
        causation_id=None,
        correlation_id=uuid4(),
        provenance=Provenance.AGENT,
        produced_at=NOW,
        payload=payload,
        digest=Ledger.digest_event(payload),
    )


def test_writes_one_json_line_per_event(tmp_path: Path) -> None:
    events = [_event(1), _event(2), _event(3)]
    path = tmp_path / ".vibey" / "handoff" / "ledger.jsonl"

    LedgerLines.write_full_ledger(events, path)

    assert LedgerLines.read_full_ledger_line_count(path) == 3


def test_creates_parent_directories(tmp_path: Path) -> None:
    path = tmp_path / "deep" / "nested" / "dir" / "ledger.jsonl"
    LedgerLines.write_full_ledger([_event(1)], path)
    assert path.exists()


def test_lines_are_ordered_by_seq_regardless_of_input_order(tmp_path: Path) -> None:
    events = [_event(3), _event(1), _event(2)]
    path = tmp_path / "ledger.jsonl"

    LedgerLines.write_full_ledger(events, path)

    seqs = [json.loads(line)["seq"] for line in path.read_text().splitlines()]
    assert seqs == [1, 2, 3]


def test_ref_digest_matches_domain_digest_range(tmp_path: Path) -> None:
    events = [_event(1), _event(2)]
    path = tmp_path / "ledger.jsonl"

    ref = LedgerLines.write_full_ledger(events, path)

    assert ref.digest == Ledger.digest_range(events)


def test_ref_fields_reflect_the_range(tmp_path: Path) -> None:
    events = [_event(5), _event(6), _event(7)]
    path = tmp_path / "ledger.jsonl"

    ref = LedgerLines.write_full_ledger(events, path)

    assert ref.from_seq == 5
    assert ref.to_seq == 7
    assert ref.event_count == 3


def test_empty_range_produces_an_empty_ref(tmp_path: Path) -> None:
    path = tmp_path / "ledger.jsonl"

    ref = LedgerLines.write_full_ledger([], path)

    assert ref.event_count == 0
    assert ref.digest == Ledger.digest_range(())
    assert path.exists()
    assert LedgerLines.read_full_ledger_line_count(path) == 0


def test_written_lines_are_valid_json_with_expected_fields(tmp_path: Path) -> None:
    event = _event(1, payload={"prompt_digest": "abc"})
    path = tmp_path / "ledger.jsonl"

    LedgerLines.write_full_ledger([event], path)

    line = path.read_text().splitlines()[0]
    parsed = json.loads(line)
    assert parsed["event_id"] == str(event.event_id)
    assert parsed["seq"] == 1
    assert parsed["kind"] == "TurnRequested"
    assert parsed["payload"] == {"prompt_digest": "abc"}


def test_custom_uri_is_used_in_the_ref(tmp_path: Path) -> None:
    path = tmp_path / "ledger.jsonl"
    ref = LedgerLines.write_full_ledger([_event(1)], path, uri="custom/path.jsonl")
    assert ref.uri == "custom/path.jsonl"


# -- the line codec both ledger files share ---------------------------------------


def test_the_line_codec_satisfies_its_interface_and_round_trips() -> None:
    event = _event(4, payload={"text": "<b>bold</b> & more"})
    line = LedgerLines.ledger_lines().encode(event)

    assert isinstance(LedgerLines.ledger_lines(), LedgerLinesInterface)
    assert "\n" not in line
    assert LedgerLines.ledger_lines().decode(line) == event
    assert LedgerLines().encode(event) == line


def test_the_handoff_file_is_written_by_the_line_codec(tmp_path: Path) -> None:
    events = [_event(1), _event(2)]
    path = tmp_path / "ledger.jsonl"
    LedgerLines.write_full_ledger(events, path)
    assert path.read_text().splitlines() == [
        LedgerLines.ledger_lines().encode(event) for event in events
    ]


@pytest.mark.parametrize(
    ("line", "message"),
    [
        ("{not json", "not JSON"),
        ("[1, 2]", "a record line must be a JSON object"),
        ('{"n": NaN}', "NaN is not a JSON number"),
        ('{"n": -Infinity}', "-Infinity is not a JSON number"),
        ('{"seq": 1}', "missing field"),
    ],
)
def test_a_line_that_is_not_a_record_is_refused(line: str, message: str) -> None:
    with pytest.raises(InvalidLedgerRecord, match=message):
        LedgerLines.ledger_lines().decode(line)


# -- a kind this vibey does not know (vibey#275) -----------------------------


class _NewerEventKind(StrEnum):
    """Stands in for a newer vibey's `EventKind`, which has a member this one lacks."""

    TRANSCRIPT_RECORDED = "TranscriptRecordedV2"


def test_an_unrecognized_kind_is_handed_on_exactly_as_a_newer_vibey_would(
    tmp_path: Path,
) -> None:
    """The no-loss non-negotiable: the event is in the file, under its own
    kind, byte for byte what a vibey that knows the kind would write -- and
    the ref's digest is the one that vibey computes too."""
    events = [_event(1), _event(2, {"transcript_ref": "runs/1/t.jsonl"}), _event(3)]
    as_newer_reads = [
        dataclasses.replace(e, kind=_NewerEventKind.TRANSCRIPT_RECORDED) if e.seq == 2 else e
        for e in events
    ]
    as_older_reads = [
        dataclasses.replace(e, kind=UnrecognizedEventKind("TranscriptRecordedV2"))
        if e.seq == 2
        else e
        for e in events
    ]
    older_path, newer_path = tmp_path / "older.jsonl", tmp_path / "newer.jsonl"

    older_ref = LedgerLines.write_full_ledger(as_older_reads, older_path)
    newer_ref = LedgerLines.write_full_ledger(as_newer_reads, newer_path)

    assert older_path.read_bytes() == newer_path.read_bytes()
    assert older_ref == newer_ref
    assert older_ref.event_count == 3
    assert older_ref.digest == Ledger.digest_range(events)
    lines = [json.loads(line) for line in older_path.read_text().splitlines()]
    assert lines[1]["kind"] == "TranscriptRecordedV2"
    assert lines[1]["payload"] == {"transcript_ref": "runs/1/t.jsonl"}
