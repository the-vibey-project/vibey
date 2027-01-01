# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`vibey measure show | ingest` (vibey#653)."""

import asyncio
import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID, uuid4

import pytest
from typer.testing import CliRunner, Result

from tests.fakes.app import InMemoryApp
from tests.fakes.measurement import InMemoryFleetLedgerProject
from vibey.bootstrap.engine.models.app_resources import AppResources
from vibey.cli.engine.controllers.main import Main
from vibey.cli.engine.services.cli_composition import CliComposition
from vibey.cli.engine.services.interfaces.measure_command_interface import (
    MeasureCommandInterface,
)
from vibey.cli.engine.services.interfaces.measurement_presenter_interface import (
    MeasurementPresenterInterface,
)
from vibey.cli.engine.services.measure_command import MeasureCommand
from vibey.cli.engine.services.measurement_presenter import MeasurementPresenter
from vibey.domain.engine.models.measured_outcome import MeasuredOutcome
from vibey.domain.engine.models.measured_subject import MeasuredSubject
from vibey.domain.engine.models.measurement import Measurement
from vibey.domain.engine.models.measurement_scope import MeasurementScope
from vibey.domain.engine.models.metric import Metric
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.reading import Reading
from vibey.domain.engine.models.subject_kind import SubjectKind
from vibey.domain.engine.services.measurement_codec import MeasurementCodec
from vibey.infrastructure.engine.services.ledger_measurement_sink import LedgerMeasurementSink
from vibey.infrastructure.gh.repositories.measurement_log import MeasurementLog

_START = datetime(2026, 1, 1, tzinfo=UTC)
_FLEET = MeasurementScope.FLEET_PROJECT_ID


def _measurement(
    name: str,
    *,
    kind: SubjectKind = SubjectKind.QUEUE,
    minute: int = 0,
    scope: MeasurementScope | None = None,
    detail: str = "",
) -> Measurement:
    ended = _START + timedelta(minutes=minute)
    return Measurement(
        measurement_id=uuid4(),
        subject=MeasuredSubject(kind, name),
        outcome=MeasuredOutcome.OK,
        started_at=ended,
        ended_at=ended,
        readings=(Reading(Metric.COUNT, 3),),
        detail=detail,
        scope=scope,
    )


def _record(app: InMemoryApp, *measurements: Measurement) -> None:
    async def go() -> None:
        async with app.open_app() as resources:
            assert resources.measurements is not None
            for measurement in measurements:
                await resources.measurements.record(measurement)

    asyncio.run(go())


def _invoke(app: InMemoryApp, *args: str) -> Result:
    return CliRunner().invoke(Main.app, ["measure", *args], obj=app.composition())


def test_show_prints_the_evidence_header_and_the_newest_measurements() -> None:
    app = InMemoryApp()
    _record(
        app,
        _measurement("queue:job", minute=1),
        _measurement("cache.get", kind=SubjectKind.SURFACE, minute=2),
        _measurement("queue:gate", minute=3, detail="deep"),
    )

    result = _invoke(app, "show", "--kind", "queue")

    assert result.exit_code == 0, result.output
    lines = result.stdout.splitlines()
    assert lines[0] == "object: measurements (kind: queue, name: any)"
    assert lines[1] == f"source: MeasurementRecorded events in the ledger of {_FLEET} (fleet)"
    assert lines[2].startswith("cutoff: newest measurement ended 2026-01-01T00:03:00+00:00 ; ")
    assert lines[3] == "state: measured (2 shown)"
    assert lines[4:] == [
        "2026-01-01T00:03:00+00:00 queue queue:gate ok count=3 (deep)",
        "2026-01-01T00:01:00+00:00 queue queue:job ok count=3",
    ]


def test_show_says_unknown_when_nothing_was_recorded() -> None:
    result = _invoke(InMemoryApp(), "show")

    assert result.exit_code == 0, result.output
    lines = result.stdout.splitlines()
    assert lines[2].startswith("cutoff: none recorded ; read at ")
    assert lines[3] == "state: unknown (no measurement recorded)"


class _BadReadings(MeasurementCodec):
    """Writes what no writer of this vibey would: readings that are not an object."""

    def encode(self, measurement: Measurement) -> dict[str, object]:
        return {**super().encode(measurement), "readings": "many"}


def _spoil(app: InMemoryApp) -> None:
    """One stored payload that cannot be read."""

    async def go() -> None:
        async with app.open_app() as resources:
            sink = LedgerMeasurementSink(
                resources.ledger, InMemoryFleetLedgerProject(), codec=_BadReadings()
            )
            await sink.record(_measurement("queue:spoiled"))

    asyncio.run(go())


def test_show_counts_unreadable_payloads_and_never_calls_them_nothing() -> None:
    app = InMemoryApp()
    _spoil(app)

    result = _invoke(app, "show")

    assert result.stdout.splitlines()[3] == (
        "state: unknown (no measurement recorded, 1 unreadable)"
    )


def test_show_counts_unreadable_payloads_beside_readable_ones() -> None:
    app = InMemoryApp()
    _record(app, _measurement("queue:job"), _measurement("queue:gate", minute=1))
    _spoil(app)

    result = _invoke(app, "show")

    assert result.stdout.splitlines()[3] == "state: measured (2 shown, 1 unreadable)"


def test_show_says_when_a_shown_measurement_lost_a_figure() -> None:
    class _OneBadReading(MeasurementCodec):
        def encode(self, measurement: Measurement) -> dict[str, object]:
            return {**super().encode(measurement), "readings": {"count": "many"}}

    app = InMemoryApp()

    async def go() -> None:
        async with app.open_app() as resources:
            sink = LedgerMeasurementSink(
                resources.ledger, InMemoryFleetLedgerProject(), codec=_OneBadReading()
            )
            await sink.record(_measurement("queue:partial"))

    asyncio.run(go())

    result = _invoke(app, "show")

    assert result.stdout.splitlines()[3] == (
        "state: measured (1 shown, 1 with unreadable readings)"
    )


def test_show_reads_a_named_project_as_well_as_the_fleet(tmp_path: Path) -> None:
    app = InMemoryApp()

    async def create() -> str:
        async with app.open_app() as resources:
            project = await resources.projects.create("alpha", tmp_path, max_cycles=5, config={})
            return str(project.project_id)

    project_id = asyncio.run(create())
    scoped = MeasurementScope(project_id=UUID(project_id), cycle=1, phase=Phase.BUILD)
    _record(app, _measurement("queue:fleet"), _measurement("queue:mine", minute=1, scope=scoped))

    alone = _invoke(app, "show")
    both = _invoke(app, "show", "--project", project_id)

    assert "queue:mine" not in alone.stdout
    assert both.stdout.splitlines()[1].endswith(f"(fleet) and of {project_id}")
    assert "queue:mine" in both.stdout and "queue:fleet" in both.stdout


def test_show_refuses_an_unknown_project() -> None:
    result = _invoke(InMemoryApp(), "show", "--project", str(uuid4()))

    assert result.exit_code == 1
    assert "unknown project" in result.output


def test_a_replayed_measurement_is_shown_once() -> None:
    app = InMemoryApp()
    twice = _measurement("queue:job")
    _record(app, twice, twice)

    result = _invoke(app, "show")

    assert result.stdout.splitlines()[3] == "state: measured (1 shown)"


def test_a_cut_by_limit_is_named_in_the_header() -> None:
    app = InMemoryApp()
    _record(app, _measurement("queue:a"), _measurement("queue:b", minute=1))

    result = _invoke(app, "show", "--limit", "1")

    assert result.stdout.splitlines()[3] == "state: measured (1 shown, older ones cut by --limit)"
    assert "queue:b" in result.stdout and "queue:a" not in result.stdout


def test_a_filter_looks_past_the_newest_limit_records() -> None:
    """Measurements of other kinds must not hide the one asked for."""
    app = InMemoryApp()
    _record(
        app,
        _measurement("queue:old"),
        _measurement("cache.get", kind=SubjectKind.SURFACE, minute=1),
    )

    result = _invoke(app, "show", "--kind", "queue", "--limit", "1")

    assert result.stdout.splitlines()[3] == "state: measured (1 shown)"
    assert "queue:old" in result.stdout


def test_a_filter_that_runs_out_of_the_scanned_records_says_so() -> None:
    app = InMemoryApp()
    _record(app, _measurement("queue:old"), _measurement("queue:new", minute=1))
    command = MeasureCommand(open_app=app.open_app, scan=1)

    result = asyncio.run(command.render(kind=None, name="queue:old", project=None, limit=1))

    assert result[3] == ("state: unknown (no measurement recorded in the newest 1 records read)")


def test_name_filters_and_json_is_one_document() -> None:
    app = InMemoryApp()
    _record(app, _measurement("queue:a"), _measurement("queue:b", minute=1))

    result = _invoke(app, "show", "--name", "queue:a", "--json")

    document = json.loads(result.stdout)
    assert sorted(document) == ["cutoff", "measurements", "object", "source", "state"]
    assert document["object"] == "measurements (kind: any, name: queue:a)"
    assert [m["subject"]["name"] for m in document["measurements"]] == ["queue:a"]


def test_an_unknown_kind_is_a_usage_error_before_anything_opens() -> None:
    def never() -> object:
        raise AssertionError("opened")

    result = CliRunner().invoke(
        Main.app,
        ["measure", "show", "--kind", "satellite"],
        obj=CliComposition(open_app=never),  # type: ignore[arg-type]
    )

    assert result.exit_code == 2
    assert "surface" in result.output and "test_run" in result.output


def _log(path: Path, *names: str) -> Path:
    log = MeasurementLog()
    for name in names:
        log.append(MeasurementCodec().encode(_measurement(name)), path)
    return path


def test_ingest_reports_each_log_and_fails_on_a_rewritten_one(tmp_path: Path) -> None:
    app = InMemoryApp()
    good = _log(tmp_path / "good.jsonl", "queue:a")
    rewritten = _log(tmp_path / "rewritten.jsonl", "queue:b")
    assert _invoke(app, "ingest", "--log", str(rewritten)).exit_code == 0
    rewritten.unlink()
    _log(rewritten, "queue:c")

    result = _invoke(app, "ingest", "--log", str(good), "--log", str(rewritten))

    assert result.exit_code == 1
    assert f"{good}: read 1, recorded 1, already ingested 0" in result.stdout
    assert "vibey measure ingest: " in result.stderr and "rewritten" in result.stderr


def test_ingest_fails_on_a_malformed_record(tmp_path: Path) -> None:
    path = tmp_path / "bad.jsonl"
    MeasurementLog().append({"schema": "vibey.measurement/1", "measurement_id": "x"}, path)

    result = _invoke(InMemoryApp(), "ingest", "--log", str(path))

    assert result.exit_code == 1
    assert "bad.jsonl seq 1" in result.stderr


def test_ingest_defaults_to_the_configured_and_harness_logs(tmp_path: Path) -> None:
    app = InMemoryApp()
    harness = _log(tmp_path / "harness.jsonl", "queue:h")
    command = MeasureCommand(open_app=app.open_app, harness_log=lambda: harness)
    lines: list[str] = []

    async def go() -> int:
        return await command.ingest([], out=lines.append, err=lines.append)

    assert asyncio.run(go()) == 0
    assert any(line.endswith(".vibey/measurements.jsonl: no log") for line in lines)
    assert f"{harness}: read 1, recorded 1, already ingested 0" in lines


def test_a_harness_log_that_does_not_exist_is_not_listed(tmp_path: Path) -> None:
    command = MeasureCommand(
        open_app=InMemoryApp().open_app, harness_log=lambda: tmp_path / "none.jsonl"
    )
    lines: list[str] = []

    assert asyncio.run(command.ingest([], out=lines.append, err=lines.append)) == 0
    assert all("none.jsonl" not in line for line in lines)


def test_the_harness_log_is_the_harness_state_dirs(tmp_path: Path) -> None:
    environ = {"HOME": str(tmp_path), "VIBEY_HARNESS_STATE_DIR": str(tmp_path / "state")}
    command = MeasureCommand(environ=environ, config_path=tmp_path / "vibey.toml")

    assert command.harness_log() == tmp_path / "state" / "measurements.jsonl"


@pytest.mark.parametrize(
    "toml", ['[test_harness]\nbackend = "satellite"\n[project]\nname = "x"\n', "not toml ["]
)
def test_an_unreadable_harness_setting_is_said_and_skipped(tmp_path: Path, toml: str) -> None:
    config = tmp_path / "vibey.toml"
    config.write_text(toml)
    said: list[str] = []
    command = MeasureCommand(environ={"HOME": str(tmp_path)}, config_path=config, warn=said.append)

    assert command.harness_log() is None
    assert said and said[0].startswith("vibey measure ingest: ")


def test_the_command_and_presenter_satisfy_their_interfaces() -> None:
    assert isinstance(MeasureCommand(), MeasureCommandInterface)
    assert isinstance(MeasurementPresenter(), MeasurementPresenterInterface)


def test_a_filtered_read_that_shows_some_still_says_what_it_did_not_read() -> None:
    app = InMemoryApp()
    _record(app, _measurement("queue:a"), _measurement("queue:b", minute=1))
    command = MeasureCommand(open_app=app.open_app, scan=1)

    result = asyncio.run(command.render(kind="queue", name=None, project=None, limit=1))

    assert result[3] == ("state: measured (1 shown, older records beyond the newest 1 not read)")


def test_ingest_without_a_measurement_port_says_so() -> None:
    app = InMemoryApp()

    @asynccontextmanager
    async def unported() -> AsyncIterator[AppResources]:
        async with app.open_app() as resources:
            yield replace(resources, measurements=None)

    said: list[str] = []
    command = MeasureCommand(open_app=unported)

    assert asyncio.run(command.ingest([], out=said.append, err=said.append)) == 1
    assert said == ["vibey measure ingest: this vibey composed no measurement port"]
