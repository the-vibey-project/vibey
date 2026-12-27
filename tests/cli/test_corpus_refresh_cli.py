# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`vibey corpus refresh`, from the command to the fleet ledger (#226)."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import date
from pathlib import Path
from types import SimpleNamespace
from uuid import UUID

import pytest
from typer.testing import CliRunner

from tests.application.test_corpus_refresher import Clock
from tests.fakes.encyclopaedia import MiniDump
from tests.fakes.ledger_publication import InMemoryLedgerSearch
from tests.fakes.ledger_repository import InMemoryLedgerRepository
from tests.fakes.measurement import InMemoryFleetLedgerProject, InMemoryMeasurements
from vibey.bootstrap.engine.services.corpus_refresh_composition import CorpusRefreshComposition
from vibey.cli.engine.controllers.main import Main
from vibey.cli.engine.services.corpus_command import CorpusCommand
from vibey.domain.engine.models.corpus_config import CorpusConfig
from vibey.domain.engine.models.event_kind import EventKind
from vibey.infrastructure.engine.services.disk_fit_check import DiskFitCheck


class Rig:
    def __init__(self, tmp_path: Path, **config: object) -> None:
        self.ledger = InMemoryLedgerRepository(projects=None)
        self.measured = InMemoryMeasurements()
        self.index = tmp_path / "wiki.sqlite3"
        self.resources = SimpleNamespace(
            measurements=self.measured,
            measure=SimpleNamespace(fleet_project_id=UUID(int=1)),
            orm=None,
            ledger=self.ledger,
            ledger_search=InMemoryLedgerSearch(self.ledger),
            clock=Clock(),
            design_corpus=CorpusConfig(index=str(self.index), **config),  # type: ignore[arg-type]
        )
        fleet = InMemoryFleetLedgerProject()
        self.command = CorpusCommand(
            open_app=self.open_app,
            composition=CorpusRefreshComposition(fleet=lambda orm, project_id: fleet),
            config_path=tmp_path / "none.toml",
        )

    @asynccontextmanager
    async def open_app(self) -> AsyncIterator[SimpleNamespace]:
        yield self.resources


def test_a_newer_dump_is_installed_recorded_once_and_then_nothing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    rig = Rig(tmp_path)
    dump = MiniDump().write(tmp_path)

    first = rig.command.refresh(dump, dump_date="2026-12-01")
    again = rig.command.refresh(dump, dump_date="2026-12-01")

    assert (first, again) == (0, 0)
    out = capsys.readouterr().out
    assert "installed and recorded" in out and "nothing to do" in out
    assert [event.kind for event in rig.ledger.events] == [EventKind.CORPUS_REFRESHED]
    assert [m.subject.name for m in rig.measured.recorded] == [
        "wikipedia:refresh",
        "wikipedia:check",
    ]


def test_an_older_dump_and_a_full_disk_are_refused(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    dump = MiniDump().write(tmp_path)
    rig = Rig(tmp_path)
    assert rig.command.refresh(dump, dump_date="2026-12-01") == 0
    newer = MiniDump().write(tmp_path, MiniDump().xml() + "\n", name="newer.xml")

    assert rig.command.refresh(newer, dump_date="2026-11-01") == 1
    assert "not newer" in capsys.readouterr().err

    full = Rig(tmp_path / "full", disk_reserve_bytes=1 << 62)
    assert full.command.refresh(dump, dump_date="2026-12-02") == 1
    assert "not enough disk space" in capsys.readouterr().err
    assert not full.index.exists() and not full.ledger.events


def test_no_measurement_port_refuses(tmp_path: Path) -> None:
    rig = Rig(tmp_path)
    rig.resources.measurements = None
    with pytest.raises(ValueError, match="measurement port"):
        CorpusRefreshComposition().refresher(
            rig.resources,  # type: ignore[arg-type]
            dump=tmp_path / "x.xml",
            dumped_on=date(2026, 12, 1),
            index=str(rig.index),
            disk=DiskFitCheck(),
        )


def test_the_default_composition_names_the_declared_fleet_project() -> None:
    orm = SimpleNamespace()
    project = CorpusRefreshComposition._fleet_project(orm, UUID(int=7))  # type: ignore[arg-type]

    assert project.project_id == UUID(int=7)


def test_the_typer_command_refuses_an_unreadable_date(tmp_path: Path) -> None:
    result = CliRunner().invoke(
        Main.app, ["corpus", "refresh", str(tmp_path / "x.xml"), "--dump-date", "latest"]
    )

    assert result.exit_code == 1 and "corpus not refreshed" in result.output


def test_build_reads_the_disk_margins_from_vibey_toml(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    dump = MiniDump().write(tmp_path)
    toml = tmp_path / "vibey.toml"
    toml.write_text(
        f'[project]\nname = "corpus"\n[design.corpus]\ndisk_reserve_bytes = {1 << 62}\n',
        encoding="utf-8",
    )
    command = CorpusCommand(config_path=toml, environ={})

    code = command.build(dump, dump_date="2026-12-01", index=str(tmp_path / "w.sqlite3"))

    assert code == 1 and "not enough disk space" in capsys.readouterr().err
