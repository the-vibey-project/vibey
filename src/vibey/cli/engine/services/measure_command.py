# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`vibey measure show | ingest` (vibey#653): read what was measured, and forward logs."""

from __future__ import annotations

import os
from collections.abc import Callable, Mapping, Sequence
from contextlib import AbstractAsyncContextManager
from pathlib import Path
from typing import Final
from uuid import UUID

import typer

from vibey.application.engine.services.interfaces.clock_interface import ClockInterface
from vibey.application.engine.services.interfaces.measurement_port_interface import (
    MeasurementPortInterface,
)
from vibey.bootstrap.engine.models.app_resources import AppResources
from vibey.cli.engine.services.cli_composition import CliComposition
from vibey.cli.engine.services.interfaces.measure_command_interface import (
    MeasureCommandInterface,
)
from vibey.cli.engine.services.interfaces.measurement_presenter_interface import (
    MeasurementPresenterInterface,
)
from vibey.cli.engine.services.measurement_presenter import MeasurementPresenter
from vibey.domain.engine.models.config_error import ConfigError
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.malformed_measurement import MalformedMeasurement
from vibey.domain.engine.models.measurement import Measurement
from vibey.domain.engine.models.subject_kind import SubjectKind
from vibey.domain.engine.services.ledger_query import LedgerQuery
from vibey.domain.engine.services.measurement_codec import MeasurementCodec
from vibey.domain.engine.services.measurement_series import MeasurementSeries
from vibey.infrastructure.engine.services.config_loader import ConfigLoader
from vibey.infrastructure.engine.services.interfaces.measurement_log_ingester_interface import (
    MeasurementLogIngesterInterface,
)
from vibey.infrastructure.engine.services.measurement_log_ingester import MeasurementLogIngester
from vibey.infrastructure.engine.services.test_harness_settings import TestHarnessSettings


class MeasureCommand(MeasureCommandInterface):
    """A filter by kind or name reads the newest `scan` records of each ledger and filters
    those: filtering only the newest `limit` would hide what other subjects push out, and
    say "nothing recorded" of something that was."""

    SCAN: Final = 10_000

    def __init__(
        self,
        *,
        presenter: MeasurementPresenterInterface | None = None,
        open_app: Callable[[], AbstractAsyncContextManager[AppResources]] = CliComposition.composed,
        ingester: Callable[
            [MeasurementPortInterface, ClockInterface], MeasurementLogIngesterInterface
        ]
        | None = None,
        harness_log: Callable[[], Path | None] | None = None,
        environ: Mapping[str, str] = os.environ,
        config_path: Path = Path("vibey.toml"),
        warn: Callable[[str], object] = lambda line: typer.echo(line, err=True),
        scan: int = SCAN,
    ) -> None:
        self._presenter = presenter or MeasurementPresenter()
        self._open_app = open_app
        self._ingester = ingester or (lambda port, clock: MeasurementLogIngester(port, clock=clock))
        self._harness_log = harness_log or self.harness_log
        self._environ = environ
        self._config_path = config_path
        self._warn = warn
        self._scan = scan

    async def render(
        self,
        *,
        kind: str | None,
        name: str | None,
        project: UUID | None,
        limit: int,
        as_json: bool = False,
    ) -> list[str]:
        # Checked before anything opens: a typo is a usage error with the database down.
        kinds = [member.value for member in SubjectKind]
        if kind is not None and kind not in kinds:
            raise typer.BadParameter(f"unknown kind {kind!r}; one of: {', '.join(kinds)}")
        filtered = kind is not None or name is not None
        query = LedgerQuery(
            kinds=frozenset({EventKind.MEASUREMENT_RECORDED}),
            limit=max(limit, self._scan) if filtered else limit,
        )
        codec = MeasurementCodec()
        found: list[Measurement] = []
        unreadable = 0
        partial = 0
        truncated = False
        async with self._open_app() as resources:
            fleet = resources.measure.fleet_project_id
            ledgers = [fleet]
            if project is not None:
                if await resources.projects.get(project) is None:
                    typer.echo(f"unknown project {project}", err=True)
                    raise typer.Exit(1)
                ledgers.append(project)
            for ledger in ledgers:
                result = await resources.ledger_search.search(ledger, query)
                truncated = truncated or result.truncated
                for event in result.events:
                    try:
                        found.append(codec.decode(event.payload))
                    except MalformedMeasurement:
                        unreadable += 1
                    else:
                        partial += bool(codec.unreadable(event.payload))
            read_at = resources.clock.now()
        wanted = [
            m
            for m in MeasurementSeries().unique(found)
            if (kind is None or str(m.subject.kind) == kind)
            and (name is None or m.subject.name == name)
        ]
        wanted.sort(key=lambda m: m.ended_at, reverse=True)
        shown = wanted[:limit]
        header = self._presenter.header(
            kind=kind,
            name=name,
            fleet=fleet,
            project=project,
            measurements=shown,
            read_at=read_at,
            unreadable=unreadable,
            partial=partial,
            cut=len(wanted) > limit or (truncated and not filtered),
            unread_beyond=query.limit if truncated and filtered else None,
        )
        if as_json:
            return [self._presenter.document(header, shown)]
        return [*header, *self._presenter.lines(shown)]

    async def ingest(
        self,
        logs: Sequence[Path],
        *,
        out: Callable[[str], object],
        err: Callable[[str], object],
    ) -> int:
        """Each log in turn; 1 when any failed or held a record nothing could read."""
        failed = False
        async with self._open_app() as resources:
            port = resources.measurements
            if port is None:
                err("vibey measure ingest: this vibey composed no measurement port")
                return 1
            paths = list(logs)
            if not paths:
                paths = [Path(entry) for entry in resources.measure.logs]
                harness = self._harness_log()
                if harness is not None and harness.exists():
                    paths.append(harness)
            for path in paths:
                if not path.exists():
                    out(f"{path}: no log")
                    continue
                try:
                    report = await self._ingester(port, resources.clock).ingest(path)
                except (ValueError, OSError) as exc:  # said, and the next log still read
                    err(f"vibey measure ingest: {exc}")
                    failed = True
                    continue
                out(
                    f"{path}: read {report.read}, recorded {report.recorded}, "
                    f"already ingested {report.skipped}"
                )
                for entry in report.malformed:
                    err(entry)
                    failed = True
        return 1 if failed else 0

    def harness_log(self) -> Path | None:
        """The test harness's measurement log, or None when its settings cannot be read
        (said, never stepped over in silence: 10.g)."""
        try:
            config = (
                ConfigLoader.load_config_from_path(self._config_path, self._environ)
                if self._config_path.exists()
                else None
            )
            settings = TestHarnessSettings.from_sources(config, self._environ)
        except (ConfigError, ValueError, OSError) as exc:
            self._warn(f"vibey measure ingest: the harness log is not read: {exc}")
            return None
        return settings.state_dir / "measurements.jsonl"
