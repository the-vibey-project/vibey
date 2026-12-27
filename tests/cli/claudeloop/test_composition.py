# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`claudeloop run` takes its collaborators from a typer-context composition (#486)."""

from __future__ import annotations

import shutil
import subprocess
import sys
import threading
from pathlib import Path

import typer
from typer.testing import CliRunner

from tests.fakes.claudeloop_cli import ClaudeloopRunFakes
from vibey.application.claudeloop.services.doctor_check import DoctorCheck
from vibey.application.claudeloop.services.resume_session import ResumeSession
from vibey.application.claudeloop.services.run_plan import RunPlan
from vibey.bootstrap.claudeloop.services.bootstrap_ops import BootstrapOps
from vibey.bootstrap.claudeloop.services.runner_context import RunnerContext
from vibey.cli.claudeloop.controllers.app import App
from vibey.cli.claudeloop.services.claudeloop_composition import ClaudeloopComposition
from vibey.cli.claudeloop.services.interfaces.claudeloop_composition_interface import (
    ClaudeloopCompositionInterface,
)
from vibey.cli.claudeloop.services.ui_thread import UiThread
from vibey.infrastructure.claudeloop.services.logging import Logging
from vibey.infrastructure.claudeloop.services.runner_config import RunnerConfig


def test_defaults_are_production() -> None:
    composition = ClaudeloopComposition()

    assert isinstance(composition, ClaudeloopCompositionInterface)
    assert composition.configure_logging == Logging.configure_logging
    assert composition.load_config == RunnerConfig.load_config
    assert composition.parse_plan_file == RunPlan.parse_plan_file
    assert composition.build_runner == RunnerContext.build_runner
    assert composition.run_from_plan_file == RunPlan.run_from_plan_file


def test_resume_and_doctor_collaborators_default_to_production() -> None:
    composition = ClaudeloopComposition()

    assert composition.build_session_catalog == RunnerContext.build_session_catalog
    assert composition.resolve_most_recent == ResumeSession.resolve_most_recent
    assert composition.resume_explicit == ResumeSession.resume_explicit
    assert composition.check_resume_backend == RunnerContext.check_resume_backend
    assert composition.build_doctor_environment == RunnerContext.build_doctor_environment
    assert composition.run_doctor == DoctorCheck.run_doctor


def test_context_object_is_found() -> None:
    given = ClaudeloopComposition()
    app = typer.Typer()
    seen: list[ClaudeloopCompositionInterface] = []

    @app.command()
    def probe(ctx: typer.Context) -> None:
        seen.append(ClaudeloopComposition.current(ctx))

    assert CliRunner().invoke(app, [], obj=given).exit_code == 0
    assert CliRunner().invoke(app, []).exit_code == 0

    assert seen[0] is given
    assert isinstance(seen[1], ClaudeloopComposition)
    assert seen[1] is not given


def test_run_reads_every_collaborator_from_the_composition(tmp_path: Path) -> None:
    plan = tmp_path / "plan.md"
    plan.write_text("# Plan\nDo something\n", encoding="utf-8")
    fakes = ClaudeloopRunFakes(tmp_path)

    result = CliRunner().invoke(App.app, ["run", str(plan)], obj=fakes.composition())

    assert result.exit_code == 0, result.output
    assert fakes.configured_logging == 1
    assert len(fakes.config_loads) == 1
    assert fakes.parsed == [plan]
    assert len(fakes.builds) == 1
    assert fakes.runs == [plan]


def test_the_ui_thread_runs_the_target_without_holding_the_process() -> None:
    ran = threading.Event()
    daemon: list[bool] = []

    def target() -> None:
        daemon.append(threading.current_thread().daemon)
        ran.set()

    UiThread.start(target)

    assert ran.wait(timeout=10)
    assert daemon == [True]


def test_the_remaining_command_collaborators_default_to_production() -> None:
    composition = ClaudeloopComposition()

    assert composition.locator is shutil.which
    assert composition.run_process is subprocess.run
    assert composition.platform() == sys.platform
    assert composition.stdout_isatty is None
    assert composition.list_savepoints == BootstrapOps.list_savepoints
    assert composition.watch_bus == BootstrapOps.watch_bus
