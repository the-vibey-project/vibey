# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The seam a test uses to hand the CLI another composition (#415)."""

import asyncio
import urllib.request
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

import pytest
import typer
from typer.testing import CliRunner

from tests.fakes.cli import (
    FakePostgresLocalService,
    FakeSigtermLatch,
    InstantSleep,
    RecordingOperatorRunner,
    RecordingTuiApp,
)
from tests.fakes.process import FakeExecutableLocator, ScriptedSyncCommandRunner
from vibey.cli.engine.controllers.main import Main
from vibey.cli.engine.services.cli_composition import CliComposition
from vibey.cli.engine.services.interfaces.cli_composition_interface import (
    CliCompositionInterface,
)
from vibey.cli.engine.services.sigterm_latch import SigtermLatch
from vibey.infrastructure.engine.controllers.handlers import Handlers
from vibey.infrastructure.engine.services.executable_locator import ExecutableLocator
from vibey.infrastructure.engine.services.postgres_local_service import PostgresLocalService
from vibey.infrastructure.engine.services.sync_command_runner import SyncCommandRunner
from vibey.tui.engine.services.vibey_dashboard_app import VibeyDashboardApp
from vibey.tui.engine.services.vibey_replay_app import VibeyReplayApp


class _Opened(Exception):
    """Raised in place of opening the app, so no database is needed."""


class _Spy:
    def __init__(self) -> None:
        self.opened = 0

    @asynccontextmanager
    async def open_app(self) -> AsyncIterator[None]:
        self.opened += 1
        raise _Opened
        yield  # pragma: no cover - makes this a generator


def _probe() -> tuple[typer.Typer, list[CliComposition]]:
    app = typer.Typer()
    seen: list[CliComposition] = []

    @app.callback()
    def root(ctx: typer.Context) -> None:
        CliComposition.bind(ctx)

    @app.command()
    def go() -> None:
        seen.append(CliComposition.current())

    return app, seen


def test_current_defaults_outside_a_context() -> None:
    first = CliComposition.current()

    assert isinstance(first, CliComposition)
    assert CliComposition.current() is not first


def test_current_finds_the_object_the_runner_passed() -> None:
    app, seen = _probe()
    mine = CliComposition(open_app=_Spy().open_app)

    result = CliRunner().invoke(app, ["go"], obj=mine)

    assert result.exit_code == 0, result.output
    assert seen == [mine]
    # The binding ends with the invocation: the next one must not inherit it.
    assert CliComposition.current() is not mine


def test_an_invocation_with_no_object_binds_nothing() -> None:
    app, seen = _probe()

    CliRunner().invoke(app, ["go"])

    assert len(seen) == 1 and CliComposition.current() is not seen[0]


def test_the_composition_satisfies_its_interface() -> None:
    assert isinstance(CliComposition(), CliCompositionInterface)


@pytest.mark.parametrize(
    "argv",
    [["gates"], ["visual", "waive", "00000000-0000-0000-0000-000000000000"]],
    ids=["command-class", "main-module"],
)
def test_the_real_app_opens_the_composition_it_was_given(argv: list[str]) -> None:
    spy = _Spy()

    result = CliRunner().invoke(Main.app, argv, obj=CliComposition(open_app=spy.open_app))

    assert spy.opened == 1, result.output


_OWN_BY_DEFAULT = (
    "engine_adapter",
    "conformance",
    "database_doctor",
    "database_security",
    "supervisor",
    "host_health",
    "ollama_residency",
    "claude_processes",
    "sabbath",
    "gate_auto_answer_sweep",
    "design_auto_accept",
    "worker_stopper",
    "log_plan",
)


def test_every_collaborator_defaults_to_production() -> None:
    composition = CliComposition()

    assert isinstance(composition.postgres_local(), PostgresLocalService)
    assert isinstance(composition.locator, ExecutableLocator)
    assert isinstance(composition.runner, SyncCommandRunner)
    assert composition.dashboard_app is VibeyDashboardApp
    assert composition.replay_app is VibeyReplayApp
    assert composition.operator_runner == Handlers.run
    assert composition.sleep is asyncio.sleep
    assert composition.sigterm is SigtermLatch.sigterm_latch()
    assert composition.on_a_terminal is None
    assert [getattr(composition, name) for name in _OWN_BY_DEFAULT] == [None] * len(_OWN_BY_DEFAULT)


def test_a_given_collaborator_is_the_one_handed_back() -> None:
    fake = RecordingTuiApp()
    replay = RecordingTuiApp()
    operator = RecordingOperatorRunner()
    sleep = InstantSleep()
    latch = FakeSigtermLatch()
    postgres = FakePostgresLocalService()
    locator = FakeExecutableLocator({})
    runner = ScriptedSyncCommandRunner()
    composition = CliComposition(
        postgres_local=lambda: postgres,
        locator=locator,
        runner=runner,
        dashboard_app=fake,
        replay_app=replay,
        operator_runner=operator,
        sleep=sleep,
        sigterm=latch,
    )

    assert composition.postgres_local() is postgres
    assert composition.locator is locator
    assert composition.runner is runner
    assert composition.dashboard_app is fake
    assert composition.replay_app is replay
    assert composition.operator_runner is operator
    assert composition.sleep is sleep
    assert composition.sigterm is latch


def test_local_http_defaults_to_urlopen() -> None:
    assert CliComposition().local_http is urllib.request.urlopen


@pytest.mark.parametrize("name", _OWN_BY_DEFAULT)
def test_a_given_seam_is_the_one_handed_back(name: str) -> None:
    collaborator: Any = object()

    assert getattr(CliComposition(**{name: collaborator}), name) is collaborator
