# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The wind-down exit code, and the command that requests one."""

from __future__ import annotations

from pathlib import Path

from typer.testing import CliRunner

from vibey.bootstrap.claudeloop.services.bootstrap_ops import BootstrapOps
from vibey.cli.claudeloop.controllers.app import App
from vibey.domain.claudeloop.models.wind_down_command import WindDownCommand
from vibey.domain.claudeloop.services.handoff_marker import HandoffMarker
from vibey.infrastructure.claudeloop.services.file_run_control import FileRunControl
from vibey.infrastructure.claudeloop.services.run_directory import RunDirectory
from vibey.infrastructure.claudeloop.services.rundir import Rundir

runner = CliRunner()


def test_the_command_is_advertised_and_explains_the_difference_from_stop() -> None:
    result = runner.invoke(App.app, ["wind-down", "--help"])
    assert result.exit_code == 0
    assert "natural break" in result.output
    assert "75" in result.output


def test_enqueue_writes_a_command_the_runner_will_actually_pick_up(tmp_path: Path) -> None:
    """The inbox only reads *.cmd.json, so a correctly-shaped payload under the
    wrong name is silently ignored -- worth pinning."""
    RunDirectory.create(Rundir.runs_root_for(tmp_path), cwd=tmp_path, run_id="r1")

    result = BootstrapOps.enqueue_wind_down(tmp_path, "r1", reason="rotate")

    assert result.run_id == "r1"
    assert result.command_type == "wind_down"
    inbox = Rundir.runs_root_for(tmp_path) / "r1" / "inbox"
    assert list(inbox.glob("*.cmd.json")), "runner polls *.cmd.json only"
    assert FileRunControl(inbox).poll() == [WindDownCommand(reason="rotate")]


def test_the_exit_code_is_not_one_of_the_taken_ones() -> None:
    """0 success, 1 failure, 2 usage, 130 operator stop. A supervisor needs to
    tell "resume me elsewhere" from all of those."""
    assert HandoffMarker.EXIT_WIND_DOWN == 75
    assert HandoffMarker.EXIT_WIND_DOWN not in {0, 1, 2, 130}
