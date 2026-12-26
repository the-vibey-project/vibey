# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Measurement logs reach the ledger once each, from a verified cursor (#650)."""

import json
import stat
from pathlib import Path
from uuid import uuid4

import pytest

from tests.fakes.measurement import InMemoryMeasurements
from tests.fakes.system import FakeClock
from vibey.domain.engine.models.measured_outcome import MeasuredOutcome
from vibey.domain.engine.models.measured_subject import MeasuredSubject
from vibey.domain.engine.models.measurement import Measurement
from vibey.domain.engine.models.subject_kind import SubjectKind
from vibey.domain.engine.services.measurement_codec import MeasurementCodec
from vibey.infrastructure.engine.models.ingest_report import IngestReport
from vibey.infrastructure.engine.repositories.file_ingest_cursor import FileIngestCursor
from vibey.infrastructure.engine.repositories.interfaces.file_ingest_cursor_interface import (
    FileIngestCursorInterface,
)
from vibey.infrastructure.engine.services.interfaces.measurement_log_ingester_interface import (
    MeasurementLogIngesterInterface,
)
from vibey.infrastructure.engine.services.measurement_log_ingester import MeasurementLogIngester
from vibey.infrastructure.gh.repositories.measurement_log import MeasurementLog
from vibey.infrastructure.gh.services.command_meter import CommandMeter


def _payload() -> dict[str, object]:
    now = FakeClock().now()
    return dict(
        MeasurementCodec().encode(
            Measurement(
                measurement_id=uuid4(),
                subject=MeasuredSubject(SubjectKind.LANE, "x"),
                outcome=MeasuredOutcome.OK,
                started_at=now,
                ended_at=now,
            )
        )
    )


def _log(path: Path, count: int) -> Path:
    for _ in range(count):
        MeasurementLog().append(_payload(), path)
    return path


def _ingester(sink: InMemoryMeasurements) -> MeasurementLogIngester:
    return MeasurementLogIngester(sink, clock=FakeClock())


async def test_a_log_is_forwarded_once(tmp_path: Path) -> None:
    path, sink = _log(tmp_path / "m.jsonl", 3), InMemoryMeasurements()

    assert await _ingester(sink).ingest(path) == IngestReport(3, 3, 0)
    assert await _ingester(sink).ingest(path) == IngestReport(3, 0, 3)
    assert len(sink.recorded) == 3


async def test_only_new_records_are_forwarded(tmp_path: Path) -> None:
    path, sink = _log(tmp_path / "m.jsonl", 1), InMemoryMeasurements()
    await _ingester(sink).ingest(path)

    _log(path, 2)

    assert await _ingester(sink).ingest(path) == IngestReport(3, 2, 1)
    assert len(sink.recorded) == 3


async def test_a_missing_log_reads_nothing(tmp_path: Path) -> None:
    sink = InMemoryMeasurements()

    assert await _ingester(sink).ingest(tmp_path / "none.jsonl") == IngestReport(0, 0, 0)


async def test_a_malformed_record_is_recorded_as_a_failed_ingest(tmp_path: Path) -> None:
    path, sink = tmp_path / "m.jsonl", InMemoryMeasurements()
    MeasurementLog().append(_payload() | {"started_at": "yesterday"}, path)

    report = await _ingester(sink).ingest(path)

    (kept,) = sink.recorded
    assert (kept.subject.name, kept.outcome) == ("vibey.measure.ingest", MeasuredOutcome.FAILED)
    assert kept.detail.startswith("m.jsonl seq 1: ")
    assert report.malformed == (kept.detail,)
    assert (await _ingester(sink).ingest(path)).skipped == 1


@pytest.mark.parametrize("cursor", [(1, "0" * 64), (9, "0" * 64)])
async def test_a_rewritten_log_is_refused(tmp_path: Path, cursor: tuple[int, str]) -> None:
    path, sink = _log(tmp_path / "m.jsonl", 2), InMemoryMeasurements()
    FileIngestCursor().save(path, *cursor)

    with pytest.raises(ValueError, match="no longer matches its ingest cursor"):
        await _ingester(sink).ingest(path)

    assert sink.recorded == []


async def test_a_sink_failure_does_not_move_the_cursor(tmp_path: Path) -> None:
    path, sink = _log(tmp_path / "m.jsonl", 1), InMemoryMeasurements()
    sink.fail_next(OSError("ledger down"))

    with pytest.raises(OSError, match="ledger down"):
        await _ingester(sink).ingest(path)

    assert FileIngestCursor().load(path) is None
    assert await _ingester(sink).ingest(path) == IngestReport(1, 1, 0)


@pytest.mark.parametrize(
    "text",
    [
        "not json",
        "[]",
        json.dumps({"seq": 0, "digest": "d"}),
        json.dumps({"seq": True, "digest": "d"}),
        json.dumps({"seq": 1, "digest": 2}),
    ],
)
def test_a_malformed_cursor_is_refused(tmp_path: Path, text: str) -> None:
    (tmp_path / "m.jsonl.ingested").write_text(text)

    with pytest.raises(ValueError, match="is not a cursor"):
        FileIngestCursor().load(tmp_path / "m.jsonl")


async def test_vibey_gh_measurements_ingest(tmp_path: Path) -> None:
    path, sink = tmp_path / "m.jsonl", InMemoryMeasurements()
    CommandMeter(path=path).run("merge-train", None, lambda: 0)

    await _ingester(sink).ingest(path)

    (kept,) = sink.recorded
    assert (kept.subject.kind, kept.subject.name) == (SubjectKind.LANE, "vibey-gh.merge-train")
    assert kept.outcome is MeasuredOutcome.OK


def test_the_cursor_is_private_and_replaced_whole(tmp_path: Path) -> None:
    path = tmp_path / "m.jsonl"

    FileIngestCursor().save(path, 2, "d")
    FileIngestCursor().save(path, 3, "e")

    cursor = tmp_path / "m.jsonl.ingested"
    assert FileIngestCursor().load(path) == (3, "e")
    assert stat.S_IMODE(cursor.stat().st_mode) == 0o600
    assert list(tmp_path.iterdir()) == [cursor]


def test_the_classes_satisfy_their_interfaces() -> None:
    assert isinstance(FileIngestCursor(), FileIngestCursorInterface)
    assert isinstance(_ingester(InMemoryMeasurements()), MeasurementLogIngesterInterface)
