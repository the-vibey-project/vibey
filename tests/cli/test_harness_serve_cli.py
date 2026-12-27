# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""`vibey test-harness serve` (issue #742), over the in-memory harness composition."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

from typer.testing import CliRunner

from tests.fakes.harness_client import ScriptedHarnessClient
from tests.fakes.harness_composition import InMemoryHarnessComposition
from vibey.cli.engine.controllers.main import Main
from vibey.cli.engine.services.harness_run_command import HarnessRunCommand
from vibey.cli.engine.services.harness_serve_command import HarnessServeCommand
from vibey.cli.engine.services.interfaces.harness_serve_command_interface import (
    HarnessServeCommandInterface,
)
from vibey.cli.engine.services.sigterm_latch import SigtermLatch
from vibey.domain.engine.contracts.test_run_request import TestRunRequest
from vibey.domain.engine.models.test_environment import TestEnvironment
from vibey.domain.engine.models.test_selection import TestSelection
from vibey.domain.engine.services.test_harness_codec import TestHarnessCodec
from vibey.infrastructure.bootstrap.models.amqp_properties import AmqpProperties
from vibey.infrastructure.engine.models.test_harness_not_configured import (
    TestHarnessNotConfigured,
)

runner = CliRunner(env={"_TYPER_FORCE_DISABLE_TERMINAL": "1"})


class FiredLatch(SigtermLatch):
    @property
    def fired(self) -> bool:
        return True


class Unconfigured(InMemoryHarnessComposition):
    def service(self):  # type: ignore[no-untyped-def]
        raise TestHarnessNotConfigured("export VIBEY_BUS_AMQP_URL or VIBEY_HARNESS_BACKEND=local")


def _request() -> TestRunRequest:
    now = datetime.now(UTC)
    return TestRunRequest(
        request_id=uuid4(),
        cwd="/memory/repo",
        selection=TestSelection(("pytest",), (), ()),
        environment=TestEnvironment("p", "d", "unset", ()),
        env=(),
        fresh=False,
        grant=False,
        requested_at=now,
        start_by=now + timedelta(minutes=5),
        requester="test",
    )


def _serve(command: HarnessServeCommand, *args: str):  # type: ignore[no-untyped-def]
    return runner.invoke(Main.app, ["test-harness", "serve", *args], obj=command)


def test_serve_starts_handles_and_drains() -> None:
    comp = InMemoryHarnessComposition()
    request = _request()

    async def publish(composition: object) -> None:
        await comp.amqp.publish(
            comp.names().exchange(),
            comp.names().routing_key(),
            TestHarnessCodec().to_bytes(request),
            AmqpProperties(),
        )
        async with asyncio.timeout(2):
            while await comp.amqp.queue_depth(comp.names().request_queue()):
                await asyncio.sleep(0.01)
        command.request_stop()

    command = HarnessServeCommand(
        composition_factory=lambda *a, **k: comp, latch=SigtermLatch(), after_start=publish
    )

    result = _serve(command)

    assert result.exit_code == 0, result.output
    assert "test-harness started: instance=memory queue=vibey.tests.memory" in result.output
    assert [handled for handled, _ in comp.instance().handled] == [request]
    assert comp.closed


def test_serve_stops_at_once_when_the_latch_fired() -> None:
    comp = InMemoryHarnessComposition()
    command = HarnessServeCommand(composition_factory=lambda *a, **k: comp, latch=FiredLatch())

    result = _serve(command)

    assert result.exit_code == 0, result.output
    assert comp.closed


def test_serve_without_a_url_exits_2(tmp_path: Path) -> None:
    comp = Unconfigured()
    command = HarnessServeCommand(composition_factory=lambda *a, **k: comp, latch=SigtermLatch())

    result = _serve(command)

    assert result.exit_code == 2
    assert "VIBEY_HARNESS_BACKEND=local" in result.stderr
    assert comp.closed


def test_serve_refuses_an_unreadable_config(tmp_path: Path) -> None:
    command = HarnessServeCommand(latch=SigtermLatch())

    result = _serve(command, "--config", str(tmp_path / "absent.toml"))

    assert result.exit_code == 2
    assert "vibey test-harness serve:" in result.stderr


def test_serve_without_an_injected_command_uses_the_shared_one(tmp_path: Path) -> None:
    result = runner.invoke(
        Main.app, ["test-harness", "serve", "--config", str(tmp_path / "absent.toml")]
    )

    assert result.exit_code == 2


def test_serve_reads_a_named_config(tmp_path: Path) -> None:
    config = tmp_path / "vibey.toml"
    config.write_text('[project]\nname = "scratch"\n')
    seen: list[object] = []

    def factory(loaded: object, environ: object, *, config_path: Path | None) -> object:
        seen.append((loaded, config_path))
        return InMemoryHarnessComposition()

    command = HarnessServeCommand(composition_factory=factory, latch=FiredLatch())

    result = _serve(command, "--config", str(config))

    assert result.exit_code == 0, result.output
    assert seen[0][1] == config  # type: ignore[index]
    assert seen[0][0] is not None  # type: ignore[index]


def test_a_stop_before_the_service_starts_is_harmless() -> None:
    command = HarnessServeCommand(latch=SigtermLatch())
    command.request_stop()
    assert isinstance(command, HarnessServeCommandInterface)


def test_run_closes_the_composition() -> None:
    comp = InMemoryHarnessComposition(client=ScriptedHarnessClient())
    command = HarnessRunCommand(composition_factory=lambda *a, **k: comp, environ={})

    runner.invoke(Main.app, ["test", "run"], obj=command)

    assert comp.closed


def test_run_with_the_rabbitmq_backend_and_no_url_exits_2(tmp_path: Path) -> None:
    environ = {"HOME": str(tmp_path), "VIBEY_HARNESS_STATE_DIR": str(tmp_path / "state")}
    command = HarnessRunCommand(environ=environ, default_config=tmp_path / "none.toml")

    result = runner.invoke(Main.app, ["test", "run", "--backend", "rabbitmq"], obj=command)

    assert result.exit_code == 2
    assert "VIBEY_BUS_AMQP_URL" in result.stderr
