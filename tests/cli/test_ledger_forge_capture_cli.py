# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`vibey ledger forge-capture` (#1573): records reach the ledger, a re-run writes nothing."""

import json
from pathlib import Path
from typing import Any

import pytest
import typer
from typer.testing import CliRunner

from tests.fakes.app import InMemoryApp
from tests.fakes.forge_records import InMemoryForgeRecordSink
from vibey.cli.engine.controllers.main import Main
from vibey.cli.engine.services.ledger_forge_capture_command import LedgerForgeCaptureCommand
from vibey.infrastructure.engine.repositories.postgres_forge_record_repository import (
    PostgresForgeRecordRepository,
)
from vibey.infrastructure.gh.models.forge_read import ForgeRead
from vibey.infrastructure.gh.models.gh_config import GhConfig


class _Reader:
    forge = "forgejo"
    repository = "o/r"

    def __init__(self, failing: str | None = None, error: Exception | None = None) -> None:
        self._failing = failing
        self._error = error

    def read(self, forge_class: str, since: str | None) -> ForgeRead:
        if self._error is not None:
            raise self._error
        if forge_class == self._failing:
            return ForgeRead(forge_class, forge_class, (), problem="refused")
        items = (("1", {"title": "one"}),) if forge_class == "issue" else ()
        return ForgeRead(forge_class, forge_class, items)


class _Selector:
    def __init__(self, reader: _Reader, repository: tuple[str, str] = ("o/r", "")) -> None:
        self._reader = reader
        self._repository = repository
        self.asked: list[dict[str, Any]] = []

    def repository_for(self, cfg: GhConfig, forge: str) -> tuple[str, str]:
        return self._repository

    def snapshot_reader(
        self, cfg: GhConfig, *, forge: str, repository: str, per_page: int
    ) -> _Reader:
        self.asked.append({"forge": forge, "repository": repository, "per_page": per_page})
        return self._reader


def _command(
    tmp_path: Path, selector: _Selector, sink: InMemoryForgeRecordSink, **kwargs: Any
) -> LedgerForgeCaptureCommand:
    app = InMemoryApp()
    values: dict[str, Any] = {
        "selector": selector,
        "load_config": lambda: GhConfig(root=tmp_path),
        "open_app": app.open_app,
        "sink": lambda resources: sink,
    }
    values.update(kwargs)
    return LedgerForgeCaptureCommand(**values)


async def _run(command: LedgerForgeCaptureCommand, **kwargs: Any) -> None:
    values: dict[str, Any] = {
        "forge": "forgejo",
        "repository": None,
        "classes": None,
        "since": None,
        "per_page": 50,
        "clock_skew": 300.0,
        "as_json": False,
    }
    values.update(kwargs)
    await command.run(**values)


async def test_a_capture_reaches_the_sink_and_a_rerun_appends_nothing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    sink = InMemoryForgeRecordSink()
    selector = _Selector(_Reader())

    await _run(_command(tmp_path, selector, sink))
    first = len(sink.rows)
    assert first == 1
    assert "issue: 1 observed, 1 appended, 1 record(s)" in capsys.readouterr().out

    await _run(_command(tmp_path, selector, sink))
    assert len(sink.rows) == first
    assert "issue: 1 observed, 0 appended, 1 record(s)" in capsys.readouterr().out
    assert selector.asked[0] == {"forge": "forgejo", "repository": "o/r", "per_page": 50}


async def test_json_prints_the_manifest_and_a_named_repository_is_used(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    selector = _Selector(_Reader())

    await _run(
        _command(tmp_path, selector, InMemoryForgeRecordSink()),
        repository="a/b",
        classes=["issue"],
        as_json=True,
    )

    assert json.loads(capsys.readouterr().out)["classes"]["issue"]["appended"] == 1
    assert selector.asked[0]["repository"] == "a/b"


async def test_a_class_that_could_not_be_looked_at_exits_1(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    command = _command(tmp_path, _Selector(_Reader(failing="label")), InMemoryForgeRecordSink())

    with pytest.raises(typer.Exit) as exit_:
        await _run(command)

    assert exit_.value.exit_code == 1
    assert "label: COULD NOT LOOK: refused" in capsys.readouterr().err


@pytest.mark.parametrize(
    ("repository", "message"),
    [(("", "no remote"), "no remote"), (("", ""), "name it with --repo")],
)
async def test_an_unknown_repository_exits_1(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    repository: tuple[str, str],
    message: str,
) -> None:
    command = _command(tmp_path, _Selector(_Reader(), repository), InMemoryForgeRecordSink())

    with pytest.raises(typer.Exit) as exit_:
        await _run(command)

    assert exit_.value.exit_code == 1
    assert message in capsys.readouterr().err


async def test_an_unknown_class_exits_2_and_an_io_failure_exits_1(tmp_path: Path) -> None:
    sink = InMemoryForgeRecordSink()
    with pytest.raises(typer.Exit) as usage:
        await _run(_command(tmp_path, _Selector(_Reader()), sink), classes=["nonsense"])
    assert usage.value.exit_code == 2

    broken = _Selector(_Reader(error=OSError("gone")))
    with pytest.raises(typer.Exit) as failed:
        await _run(_command(tmp_path, broken, sink))
    assert failed.value.exit_code == 1


def test_the_default_sink_is_postgres_and_the_command_is_registered() -> None:
    resources = type("R", (), {"orm": object()})()

    sink = LedgerForgeCaptureCommand.postgres_sink(resources)

    assert isinstance(sink, PostgresForgeRecordRepository)
    result = CliRunner().invoke(Main.app, ["ledger", "forge-capture", "--help"])
    assert result.exit_code == 0
    assert "--forge" in result.output


async def test_an_unselected_class_is_left_out_of_the_summary(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    command = _command(tmp_path, _Selector(_Reader()), InMemoryForgeRecordSink())

    await _run(command, classes=["issue"])

    out = capsys.readouterr().out
    assert "issue:" in out
    assert "label" not in out


def test_the_cli_parses_the_classes_and_reports_an_unnamed_repository(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)

    result = CliRunner().invoke(
        Main.app, ["ledger", "forge-capture", "--forge", "forgejo", "--classes", "issue, label"]
    )

    assert result.exit_code == 1
    assert "could not tell which repository to read" in result.output
