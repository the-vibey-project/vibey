# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`vibey surface serve` and `ping`: the lane process, and asking each lane who it is (#1010)."""

import asyncio
import json
import os
import signal
from collections.abc import Awaitable, Callable
from typing import Any

import pytest
from typer.testing import CliRunner

from tests.fakes.app import InMemoryApp
from vibey.bootstrap.engine.services.surface_composition import SurfaceComposition
from vibey.cli.engine.controllers.main import Main
from vibey.cli.engine.services.cli_composition import CliComposition
from vibey.cli.engine.services.interfaces.surface_ping_command_interface import (
    SurfacePingCommandInterface,
)
from vibey.cli.engine.services.interfaces.surface_serve_command_interface import (
    SurfaceServeCommandInterface,
)
from vibey.cli.engine.services.sigterm_latch import SigtermLatch
from vibey.cli.engine.services.surface_ping_command import SurfacePingCommand
from vibey.cli.engine.services.surface_serve_command import SurfaceServeCommand
from vibey.domain.engine.models.surface_name import SurfaceName
from vibey.domain.engine.services.surface_catalogue import SurfaceCatalogue
from vibey.infrastructure.bootstrap.services.in_memory_amqp_client import InMemoryAmqpClient
from vibey.infrastructure.bootstrap.services.in_memory_amqp_lease import InMemoryAmqpLease
from vibey.infrastructure.bootstrap.services.in_memory_amqp_leases import InMemoryAmqpLeases
from vibey.infrastructure.engine.services.config_loader import ConfigLoader
from vibey.infrastructure.engine.services.in_memory_bus import InMemoryBus

URL = "amqp://u:p@h:5672/"
QUEUE = {
    "VIBEY_SURFACES_TRANSPORT": "queue",
    "VIBEY_BUS_AMQP_URL": URL,
    "VIBEY_SURFACES_READ_TIMEOUT_SECONDS": "1",
    "VIBEY_SURFACES_OPERATION_TIMEOUT_SECONDS": "1",
    "VIBEY_SURFACES_ADAPTER_TIMEOUT_SECONDS": "1",
}


class SharedBroker(InMemoryAmqpClient):
    """One broker for every connection: one side closing does not close the others."""

    async def close(self) -> None:
        return None


class Leases(InMemoryAmqpLeases):
    def __init__(self) -> None:
        super().__init__()
        self.taken: list[InMemoryAmqpLease] = []

    async def acquire_exclusive(self, name: str) -> InMemoryAmqpLease | None:
        lease = await super().acquire_exclusive(name)
        if lease is not None:
            self.taken.append(lease)
        return lease


class Surfaces:
    """The composition seam: every composition made shares one broker and lease table."""

    def __init__(
        self,
        environ: dict[str, str] | None = None,
        during: Callable[[SurfaceComposition], Awaitable[None]] | None = None,
    ) -> None:
        self.environ = QUEUE if environ is None else environ
        self.broker = SharedBroker()
        self.leases = Leases()
        self.during = during
        self.driven: list[asyncio.Task[None]] = []

    def __call__(self, **given: Any) -> SurfaceComposition:
        composition = SurfaceComposition(
            config=ConfigLoader.load_config_from_environment(self.environ),
            environ=self.environ,
            clock=given["clock"],
            logger=given["logger"],
            amqp_factory=lambda _: self.broker,
            leases_factory=lambda _: self.leases,
        )
        if self.during is not None:
            self.driven.append(asyncio.ensure_future(self.during(composition)))
        return composition

    def cli(self, app: InMemoryApp | None = None) -> CliComposition:
        app = app or InMemoryApp()
        return CliComposition(open_app=app.open_app, surface_composition=self)


def _invoke(*args: str, obj: CliComposition | None = None):  # type: ignore[no-untyped-def]
    return CliRunner().invoke(Main.app, ["surface", *args], obj=obj, terminal_width=200)


async def _until(condition: Callable[[], object]) -> None:
    async with asyncio.timeout(10):
        while not condition():
            await asyncio.sleep(0)


def test_serving_the_bus_is_refused_with_the_exemption() -> None:
    result = _invoke("serve", "bus")
    assert result.exit_code == 2
    assert "bus" in result.output


def test_an_unknown_surface_is_refused_with_the_names() -> None:
    result = _invoke("serve", "nope")
    assert result.exit_code == 2
    with pytest.raises(Exception, match="unknown surface 'nope'; one of: tracker, .*siem"):
        SurfaceServeCommand().names("nope", False)


def test_the_bus_refusal_carries_its_reason() -> None:
    with pytest.raises(Exception) as refused:
        SurfaceServeCommand().names("bus", False)
    assert str(refused.value) == SurfaceCatalogue.BUS_EXEMPT_MESSAGE


@pytest.mark.parametrize("command", ["serve", "ping"])
@pytest.mark.parametrize("args", [[], ["tracker", "--all"]])
def test_exactly_one_name_or_all(command: str, args: list[str]) -> None:
    assert _invoke(command, *args).exit_code == 2


def test_serve_runs_a_lane_until_signalled() -> None:
    answered: list[str] = []

    async def use(composition: SurfaceComposition) -> None:
        selected = composition.select(InMemoryBus())
        answered.append(await selected.tracker.create_ticket("t", "d"))
        os.kill(os.getpid(), signal.SIGTERM)

    surfaces = Surfaces(during=use)
    result = _invoke("serve", "tracker", obj=surfaces.cli())
    assert result.exit_code == 0, result.output
    assert answered
    assert len(surfaces.leases.taken) == 1


async def test_a_signal_remembered_at_startup_stops_the_lanes() -> None:
    previous = signal.getsignal(signal.SIGTERM)
    latch = SigtermLatch()
    stop = asyncio.Event()
    try:
        latch.arm()
        os.kill(os.getpid(), signal.SIGTERM)
        await _until(lambda: latch.fired)
        app = InMemoryApp()
        command = SurfaceServeCommand(open_app=app.open_app, latch=latch)
        token = CliComposition._bound.set(Surfaces().cli(app))
        try:
            async with asyncio.timeout(10):
                assert await command.run((SurfaceName.TRACKER,), stop) == 0
        finally:
            CliComposition._bound.reset(token)
        assert stop.is_set()
    finally:
        signal.signal(signal.SIGTERM, previous)


def test_a_lost_lease_stops_every_lane_and_exits_three() -> None:
    surfaces = Surfaces()

    async def lose(composition: SurfaceComposition) -> None:
        await _until(lambda: len(surfaces.leases.taken) == len(SurfaceName))
        surfaces.leases.taken[0].simulate_loss()

    surfaces.during = lose
    result = _invoke("serve", "--all", obj=surfaces.cli())
    assert result.exit_code == 3, result.output


async def test_ping_all_reports_every_lane(capsys: pytest.CaptureFixture[str]) -> None:
    surfaces = Surfaces()
    composed = surfaces.cli()
    stops = {name: asyncio.Event() for name in SurfaceName}
    async with InMemoryApp().open_app() as resources:
        hosting = composed.compose_surfaces()
        lanes = {
            name: asyncio.ensure_future(hosting.host(name, resources).run(stop))
            for name, stop in stops.items()
        }
        await _until(lambda: len(surfaces.leases.taken) == len(SurfaceName))
        command = SurfacePingCommand(current=lambda: composed)
        try:
            capsys.readouterr()
            assert await command.run(tuple(SurfaceName), as_json=False) == 0
            lines = [x for x in capsys.readouterr().out.splitlines() if x.startswith("surface ")]
            assert len(lines) == len(SurfaceName)
            assert all(": ok instance=" in line for line in lines)

            assert await command.run((SurfaceName.EMAIL,), as_json=True) == 0
            document = capsys.readouterr().out
            assert json.loads(document[document.index("{\n") :])["email"]["ok"] is True

            stops[SurfaceName.DOCS].set()
            assert await lanes[SurfaceName.DOCS] == 0
            assert await command.run(tuple(SurfaceName), as_json=False) == 1
            assert "surface docs: unavailable (" in capsys.readouterr().out
        finally:
            for stop in stops.values():
                stop.set()
            await asyncio.gather(*lanes.values())


def test_ping_without_a_bus_names_the_remedy() -> None:
    surfaces = Surfaces(environ={})
    result = _invoke("ping", "--all", obj=surfaces.cli())
    assert result.exit_code == 1
    lines = [x for x in result.output.splitlines() if x.startswith("surface ")]
    assert len(lines) == len(SurfaceName)
    assert "export VIBEY_BUS_AMQP_URL=" in lines[0]


def test_ping_json_is_one_document() -> None:
    result = _invoke("ping", "email", "--json", obj=Surfaces(environ={}).cli())
    assert result.exit_code == 1
    document = json.loads(result.stdout)
    assert document["email"]["ok"] is False


def test_the_commands_satisfy_their_interfaces() -> None:
    assert isinstance(SurfaceServeCommand(), SurfaceServeCommandInterface)
    assert isinstance(SurfacePingCommand(), SurfacePingCommandInterface)
