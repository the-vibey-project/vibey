# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A run's result is persisted atomically, and a loop records its measurements (#555)."""

import ast
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID, uuid4

import pytest
import structlog

from tests.fakes.loops import InMemoryLoopMeasurementLog, InMemoryRunResultStore
from vibey.domain.engine.models.loop import Loop
from vibey.domain.engine.models.loop_measurement import LoopMeasurement
from vibey.domain.engine.models.measurement_subject import MeasurementSubject
from vibey.domain.engine.models.run_progress import RunProgress
from vibey.domain.engine.models.run_result import RunResult
from vibey.domain.engine.models.run_status import RunStatus
from vibey.domain.engine.services.run_protocol_codec import RunProtocolCodec
from vibey.infrastructure.engine.repositories.interfaces.loop_measurement_log_interface import (
    LoopMeasurementLogInterface,
)
from vibey.infrastructure.engine.repositories.interfaces.run_result_store_interface import (
    RunResultStoreInterface,
)
from vibey.infrastructure.engine.repositories.loop_measurement_log import LoopMeasurementLog
from vibey.infrastructure.engine.repositories.run_result_store import RunResultStore

NOW = datetime(2026, 9, 22, 12, 0, tzinfo=UTC)


def _result(run_id: UUID, detail: str = "") -> RunResult:
    return RunResult(
        run_id=run_id,
        status=RunStatus.EXITED,
        exit_code=0,
        meta_status="finished",
        started_at=NOW,
        finished_at=NOW + timedelta(seconds=5),
        detail=detail,
        stdout=None,
        stderr=None,
        cached_at=None,
    )


def _measurement(outcome: str = "exited:0") -> LoopMeasurement:
    return LoopMeasurement(
        loop_id=Loop.SOVEREIGNLOOP,
        subject=MeasurementSubject.RUN,
        at=NOW,
        seat="gpt-oss-20b",
        engine_id="sovereignloop",
        model="gpt-oss:20b",
        latency_ms=1200.5,
        waited_seconds=3.0,
        outcome=outcome,
    )


def test_round_trip(tmp_path: Path) -> None:
    store, result = RunResultStore(), _result(uuid4())

    store.write(str(tmp_path), result)

    assert store.read(str(tmp_path), result.run_id) == result
    target = tmp_path / ".vibey" / "diagnostics" / f"{result.run_id}.result.json"
    assert store.path(str(tmp_path), result.run_id) == target
    assert target.exists()


def test_write_replaces_atomically_and_leaves_no_temp_file(tmp_path: Path) -> None:
    store, run_id = RunResultStore(), uuid4()

    store.write(str(tmp_path), _result(run_id, "first"))
    store.write(str(tmp_path), _result(run_id, "second"))

    stored = store.read(str(tmp_path), run_id)
    assert stored is not None and stored.detail == "second"
    names = sorted(p.name for p in (tmp_path / ".vibey" / "diagnostics").iterdir())
    assert names == [f"{run_id}.result.json"]


def test_a_failed_write_leaves_no_temp_file(tmp_path: Path) -> None:
    store, run_id = RunResultStore(), uuid4()
    store.path(str(tmp_path), run_id).mkdir(parents=True)

    with pytest.raises(OSError):
        store.write(str(tmp_path), _result(run_id))

    assert len(list((tmp_path / ".vibey" / "diagnostics").iterdir())) == 1


def test_missing_and_malformed_read_none(tmp_path: Path) -> None:
    store, run_id, cwd = RunResultStore(), uuid4(), str(tmp_path)
    target = store.path(cwd, run_id)

    with structlog.testing.capture_logs() as logs:
        assert store.read(cwd, run_id) is None
    assert logs == []

    target.parent.mkdir(parents=True)
    progress = RunProgress(run_id=run_id, seq=1, line="working")
    bodies = (
        b"not json",
        RunProtocolCodec().to_bytes(progress),
        RunProtocolCodec().to_bytes(_result(uuid4())),
    )
    for body in bodies:
        target.write_bytes(body)
        with structlog.testing.capture_logs() as logs:
            assert store.read(cwd, run_id) is None
        assert [entry["event"] for entry in logs] == ["run_result_unreadable"]


def test_measurements_append_one_sorted_json_line_each(tmp_path: Path) -> None:
    log = LoopMeasurementLog(tmp_path / "state" / "loops" / "measurements.jsonl")
    first, second = _measurement(), _measurement("exited:1")

    log.record(first)
    log.record(second)

    lines = log.path.read_text(encoding="utf-8").splitlines()
    assert [json.loads(line) for line in lines] == [first.to_record(), second.to_record()]
    assert all(line == json.dumps(json.loads(line), sort_keys=True) for line in lines)


def test_measurements_never_truncate_an_existing_log(tmp_path: Path) -> None:
    path = tmp_path / "m.jsonl"
    path.write_text("previous\n", encoding="utf-8")

    LoopMeasurementLog(path).record(_measurement())

    lines = path.read_text(encoding="utf-8").splitlines()
    assert lines[0] == "previous"
    assert len(lines) == 2


def test_each_measurement_is_logged_as_loop_measured(tmp_path: Path) -> None:
    measurement = _measurement()

    with structlog.testing.capture_logs() as logs:
        LoopMeasurementLog(tmp_path / "m.jsonl").record(measurement)

    [entry] = logs
    assert entry["event"] == "loop_measured"
    assert entry["log_level"] == "info"
    assert {key: entry[key] for key in measurement.to_record()} == measurement.to_record()


def test_the_loop_service_needs_no_database() -> None:
    import vibey.infrastructure.engine.repositories.loop_measurement_log as measurements
    import vibey.infrastructure.engine.repositories.run_result_store as results

    forbidden = ("asyncpg", "sqlalchemy", "psycopg", "vibey.infrastructure.engine.db")
    for module in (measurements, results):
        tree = ast.parse(Path(str(module.__file__)).read_text(encoding="utf-8"))
        named = [a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names]
        named += [str(n.module) for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)]
        offending = [name for name in named if name.startswith(forbidden)]
        assert offending == [], (
            f"{module.__name__} imports {offending}: the loop needs only the broker and the "
            "shared volume (ADR-0046 §2)"
        )


def test_classes_and_fakes_satisfy_their_interfaces(tmp_path: Path) -> None:
    assert isinstance(RunResultStore(), RunResultStoreInterface)
    assert isinstance(InMemoryRunResultStore(), RunResultStoreInterface)
    assert isinstance(LoopMeasurementLog(tmp_path / "m.jsonl"), LoopMeasurementLogInterface)
    assert isinstance(InMemoryLoopMeasurementLog(), LoopMeasurementLogInterface)
    fake, result = InMemoryRunResultStore(), _result(uuid4())
    fake.write("w", result)
    assert fake.read("w", result.run_id) == result
    assert fake.path("w", result.run_id).name == f"{result.run_id}.result.json"
    log = InMemoryLoopMeasurementLog()
    log.record(_measurement())
    assert (log.path.name, log.records) == ("measurements.jsonl", [_measurement()])
    with pytest.raises(OSError):
        InMemoryRunResultStore(fail_with=OSError("disk full")).write("w", result)
