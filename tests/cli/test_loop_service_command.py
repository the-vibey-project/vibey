# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`vibey loop-service` (#609): its exit codes, and the signal drain."""

import asyncio
import os
import signal
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import pytest
from typer.testing import CliRunner

from vibey.bootstrap.engine.services.loop_service_composition import LoopServiceComposition
from vibey.cli.engine.controllers.main import Main
from vibey.cli.engine.services.interfaces.loop_service_command_interface import (
    LoopServiceCommandInterface,
)
from vibey.cli.engine.services.loop_service_command import LoopServiceCommand
from vibey.cli.engine.services.loop_support import LoopSupport
from vibey.domain.engine.models.loop import Loop
from vibey.domain.engine.models.loop_instance_refused import LoopInstanceRefused
from vibey.domain.engine.models.vibey_config import VibeyConfig
from vibey.infrastructure.bootstrap.models.amqp_not_connected import AmqpNotConnected
from vibey.infrastructure.engine.models.loop_service_not_configured import (
    LoopServiceNotConfigured,
)
from vibey.infrastructure.engine.models.loop_service_role import LoopServiceRole


class Process:
    """A scripted loop-service process."""

    def __init__(
        self,
        *,
        start_error: Exception | None = None,
        run_error: Exception | None = None,
        signal_on_start: signal.Signals | None = signal.SIGTERM,
        returns: bool = False,
    ) -> None:
        self.start_error = start_error
        self.run_error = run_error
        self.signal_on_start = signal_on_start
        self.returns = returns
        self.stopped_with: float | None = None

    async def start(self) -> None:
        if self.start_error is not None:
            raise self.start_error
        if self.signal_on_start is not None:
            os.kill(os.getpid(), self.signal_on_start)

    async def run_forever(self) -> None:
        if self.run_error is not None:
            raise self.run_error
        if not self.returns:
            await asyncio.Event().wait()

    async def stop(self, grace_seconds: float) -> None:
        self.stopped_with = grace_seconds


class Composition:
    """The composition seam, handing out one scripted process."""

    def __init__(self, process: Process, *, build_error: Exception | None = None) -> None:
        self.process = process
        self.build_error = build_error
        self.composed: dict[str, Any] = {}
        self.built: dict[str, Any] = {}
        self.closed = False

    def __call__(self, **composed: Any) -> "Composition":
        self.composed = composed
        return self

    async def build(self, **built: Any) -> Process:
        self.built = built
        if self.build_error is not None:
            raise self.build_error
        return self.process

    def grace_seconds(self, loop_id: Loop) -> float:
        return 7.0

    async def aclose(self) -> None:
        self.closed = True


def command(composition: Composition, project: Path) -> LoopServiceCommand:
    return LoopServiceCommand(
        environ={}, compose=composition, project_dir=lambda: project, instance="host:1"
    )


async def serve(
    composition: Composition,
    project: Path,
    *,
    loop: str = "paidloop",
    role: str = "all",
    seats: Sequence[str] = (),
) -> int:
    return await command(composition, project).run(loop=loop, role=role, seats=seats, capacity=None)


def test_the_command_and_its_defaults() -> None:
    assert isinstance(LoopServiceCommand(), LoopServiceCommandInterface)
    assert LoopSupport.service_instance() is LoopSupport.service_instance()
    assert LoopServiceCommand()._compose is LoopServiceComposition


@pytest.mark.parametrize("signum", [signal.SIGTERM, signal.SIGINT])
async def test_a_signal_drains_the_process_and_exits_0(
    tmp_path: Path, signum: signal.Signals
) -> None:
    composition = Composition(Process(signal_on_start=signum))

    code = await serve(composition, tmp_path, role="seat", seats=("claudeloop",))

    assert code == 0
    assert composition.process.stopped_with == 7.0
    assert composition.closed
    assert composition.built == {
        "loop_id": Loop.PAIDLOOP,
        "role": LoopServiceRole.SEAT,
        "seats": ("claudeloop",),
        "capacity": None,
    }
    assert composition.composed["instance"] == "host:1"


async def test_a_process_that_ends_by_itself_is_stopped_too(tmp_path: Path) -> None:
    composition = Composition(Process(signal_on_start=None, returns=True))

    assert await serve(composition, tmp_path) == 0
    assert composition.process.stopped_with == 7.0


async def test_the_project_vibey_toml_is_read(tmp_path: Path) -> None:
    (tmp_path / "vibey.toml").write_text(
        '[project]\nname = "loops"\n[loop_services]\nstate_dir = "/work/loops"\n'
    )
    composition = Composition(Process())

    await serve(composition, tmp_path)

    config = composition.composed["config"]
    assert isinstance(config, VibeyConfig)
    assert config.loop_services.state_dir == "/work/loops"


@pytest.mark.parametrize(
    ("loop", "role", "message"),
    [
        ("bogus", "all", "loop must be 'sovereignloop' or 'paidloop', not 'bogus'"),
        ("paidloop", "bogus", "--role must be 'all', 'router', or 'seat', not 'bogus'"),
    ],
)
async def test_an_unknown_loop_or_role_composes_nothing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], loop: str, role: str, message: str
) -> None:
    composition = Composition(Process())

    assert await serve(composition, tmp_path, loop=loop, role=role) == 2
    assert message in capsys.readouterr().err
    assert composition.composed == {}


@pytest.mark.parametrize(
    "error", [ValueError("--role seat needs exactly one --seat"), LoopServiceNotConfigured()]
)
async def test_what_the_build_refuses_exits_2(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], error: Exception
) -> None:
    composition = Composition(Process(), build_error=error)

    assert await serve(composition, tmp_path) == 2
    assert str(error) in capsys.readouterr().err
    assert composition.closed


async def test_a_second_instance_exits_78_naming_the_rule(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    refused = LoopInstanceRefused("vibey.runs.paidloop")
    composition = Composition(Process(start_error=refused))

    assert await serve(composition, tmp_path) == 78
    assert "sub-doctrine 8.c" in capsys.readouterr().err
    assert composition.closed


async def test_a_broker_failure_exits_1(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    composition = Composition(Process(), build_error=AmqpNotConnected("no broker"))

    assert await serve(composition, tmp_path) == 1
    assert "the loop bus failed: no broker" in capsys.readouterr().err
    assert composition.closed


async def test_a_crash_while_serving_is_raised_after_the_drain(tmp_path: Path) -> None:
    composition = Composition(Process(run_error=RuntimeError("boom"), signal_on_start=None))

    with pytest.raises(RuntimeError, match="boom"):
        await serve(composition, tmp_path)
    assert composition.process.stopped_with == 7.0
    assert composition.closed


def test_the_cli_passes_its_options_through(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("VIBEY_BUS_AMQP_URL", raising=False)

    result = CliRunner().invoke(Main.app, ["loop-service", "--loop", "paidloop"])

    assert result.exit_code == 2
    assert "export VIBEY_BUS_AMQP_URL" in result.output
