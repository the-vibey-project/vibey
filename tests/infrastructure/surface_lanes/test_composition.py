# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`SurfaceComposition` wires the surface lanes, and `build_app` chooses through it (#1008)."""

import asyncio

import pytest

from tests.fakes.app import InMemoryApp
from tests.fakes.observability import RecordingLogger
from tests.fakes.system import FakeClock
from vibey.bootstrap.engine.services.interfaces.surface_composition_interface import (
    SurfaceCompositionInterface,
)
from vibey.bootstrap.engine.services.interfaces.surface_lane_resources_interface import (
    SurfaceLaneResourcesInterface,
)
from vibey.bootstrap.engine.services.surface_composition import SurfaceComposition
from vibey.domain.engine.models.project_config import ProjectConfig
from vibey.domain.engine.models.surface_name import SurfaceName
from vibey.domain.engine.models.surface_transport_not_configured import (
    SurfaceTransportNotConfigured,
)
from vibey.domain.engine.models.surfaces_config import SurfacesConfig
from vibey.domain.engine.models.tracker_config import TrackerConfig
from vibey.domain.engine.models.vibey_config import VibeyConfig
from vibey.domain.engine.services.config import Config
from vibey.infrastructure.bootstrap.models.amqp_settings import AmqpSettings
from vibey.infrastructure.bootstrap.services.in_memory_amqp_client import InMemoryAmqpClient
from vibey.infrastructure.bootstrap.services.in_memory_amqp_leases import InMemoryAmqpLeases
from vibey.infrastructure.engine.services.config_loader import ConfigLoader
from vibey.infrastructure.engine.services.in_memory_bus import InMemoryBus
from vibey.infrastructure.engine.services.queued_tracker import QueuedTracker

URL = "amqp://u:p@h:5672/"
QUEUE = {"VIBEY_SURFACES_TRANSPORT": "queue", "VIBEY_BUS_AMQP_URL": URL}


class Factories:
    """One broker and one lease table, and every connection asked for."""

    def __init__(self) -> None:
        self.amqp = InMemoryAmqpClient()
        self.leases = InMemoryAmqpLeases()
        self.clients: list[AmqpSettings] = []
        self.holders: list[AmqpSettings] = []

    def client(self, settings: AmqpSettings) -> InMemoryAmqpClient:
        self.clients.append(settings)
        return self.amqp

    def holder(self, settings: AmqpSettings) -> InMemoryAmqpLeases:
        self.holders.append(settings)
        return self.leases


def _config(environ: dict[str, str]) -> VibeyConfig:
    return ConfigLoader.load_config_from_environment(environ)


def _composition(
    environ: dict[str, str], factories: Factories, config: VibeyConfig | None = None
) -> SurfaceComposition:
    return SurfaceComposition(
        config=_config(environ) if config is None else config,
        environ=environ,
        clock=FakeClock(),
        logger=RecordingLogger(),
        amqp_factory=factories.client,
        leases_factory=factories.holder,
    )


async def test_direct_builds_no_amqp_client() -> None:
    factories = Factories()
    composition = _composition({"VIBEY_SURFACES_TRANSPORT": "direct"}, factories)
    selected = composition.select(InMemoryBus())
    assert selected.transport == "direct"
    assert type(selected.tracker).__name__ == "InMemoryTracker"
    assert selected.lane_client is None
    await composition.aclose()
    assert factories.clients == []


def test_no_config_means_the_queue_default_which_needs_a_url() -> None:
    composition = SurfaceComposition(
        config=None, environ={}, clock=FakeClock(), logger=RecordingLogger()
    )
    with pytest.raises(SurfaceTransportNotConfigured):
        composition.select(InMemoryBus())


def test_no_config_still_takes_the_direct_opt_out_from_the_environment() -> None:
    composition = SurfaceComposition(
        config=None,
        environ={"VIBEY_SURFACES_TRANSPORT": "direct"},
        clock=FakeClock(),
        logger=RecordingLogger(),
    )
    assert composition.select(InMemoryBus()).transport == "direct"


def test_queue_selects_queued_ports_over_one_client() -> None:
    factories = Factories()
    bus = InMemoryBus()
    environ = {**QUEUE, "VIBEY_BUS_PREFIX": "other"}
    composition = _composition(environ, factories)
    selected = composition.select(bus)
    assert isinstance(selected.tracker, QueuedTracker)
    assert selected.bus is bus
    assert selected.lane_client is composition.lane_client()
    assert [s.connection_name for s in factories.clients] == ["vibey.surfaces.client"]
    assert factories.clients[0].url == URL


def test_a_queued_transport_without_a_url_is_refused() -> None:
    environ = {"VIBEY_SURFACES_TRANSPORT": "queue"}
    composition = _composition(environ, Factories())
    with pytest.raises(SurfaceTransportNotConfigured):
        composition.select(InMemoryBus())
    with pytest.raises(SurfaceTransportNotConfigured):
        composition.host(SurfaceName.TRACKER, None)  # type: ignore[arg-type]


async def test_queue_without_a_url_fails_the_start() -> None:
    app = InMemoryApp(config=_config({"VIBEY_SURFACES_TRANSPORT": "queue"}))
    with pytest.raises(SurfaceTransportNotConfigured):
        async with app.open_app():
            pytest.fail("the app started")


async def test_build_app_hands_out_the_queued_client_and_closes_it() -> None:
    app = InMemoryApp(config=_config(QUEUE))
    async with app.open_app() as resources:
        assert resources.surface_client is not None
        assert isinstance(resources.tracker.inner, QueuedTracker)
        assert resources.surface_caller is not None
        assert isinstance(resources, SurfaceLaneResourcesInterface)


def test_queue_is_the_default_transport() -> None:
    assert Config.parse_config({"project": {"name": "x"}}).surfaces.transport == "queue"


async def test_build_app_keeps_direct_surfaces_in_process() -> None:
    config = _config({"VIBEY_SURFACES_TRANSPORT": "direct"})
    async with InMemoryApp(config=config).open_app() as resources:
        assert resources.surface_client is None
        assert resources.surface_caller is not None


async def test_direct_after_the_flip_warns_that_8f_is_not_held(
    capsys: pytest.CaptureFixture[str], caplog: pytest.LogCaptureFixture
) -> None:
    config = VibeyConfig(
        project=ProjectConfig(name="demo"),
        tracker=TrackerConfig(url="http://plane", token="t", workspace_slug="w", project_id="p"),
        surfaces=SurfacesConfig(transport="direct"),
    )
    async with InMemoryApp(config=config).open_app() as resources:
        assert type(resources.tracker.inner).__name__ == "PlaneTrackerAdapter"
    said = capsys.readouterr()
    assert "surface.transport.direct" in said.out + said.err + caplog.text


@pytest.mark.parametrize("surface", [SurfaceName.TRACKER, SurfaceName.DOCS])
async def test_a_host_serves_until_stopped(surface: SurfaceName) -> None:
    factories = Factories()
    composition = _composition(QUEUE, factories)
    stop = asyncio.Event()
    async with InMemoryApp().open_app() as resources:
        running = asyncio.create_task(composition.host(surface, resources).run(stop))
        async with asyncio.timeout(5):
            answer = await composition.lane_client().ping(surface)
        assert answer["instance"] == f"{composition.caller.process}/{surface.value}"
        assert str(answer["backend"]).startswith("InMemory")
        stop.set()
        assert await running == 0
    await composition.aclose()
    assert [s.connection_name for s in factories.clients] == [
        f"vibey.surface.{surface.value}",
        "vibey.surfaces.client",
    ]
    assert [s.connection_name for s in factories.holders] == [f"vibey.surface.{surface.value}"]


async def test_a_host_serves_a_queued_call_end_to_end() -> None:
    composition = _composition(QUEUE, Factories())
    stop = asyncio.Event()
    async with InMemoryApp().open_app() as resources:
        selected = composition.select(InMemoryBus())
        running = asyncio.create_task(composition.host(SurfaceName.TRACKER, resources).run(stop))
        async with asyncio.timeout(5):
            ticket = await selected.tracker.create_ticket("t", "d")
        assert ticket
        stop.set()
        assert await running == 0
    await composition.aclose()


@pytest.mark.parametrize(
    ("url", "backend"),
    [("redis://127.0.0.1:1/0", "PipelinedRedisCache"), (None, "InMemoryCache")],
)
async def test_the_cache_host_pipelines_when_a_cache_url_is_set(
    url: str | None, backend: str
) -> None:
    environ = dict(QUEUE) if url is None else {**QUEUE, "VIBEY_CACHE_URL": url}
    composition = _composition(environ, Factories())
    stop = asyncio.Event()
    async with InMemoryApp().open_app() as resources:
        running = asyncio.create_task(composition.host(SurfaceName.CACHE, resources).run(stop))
        async with asyncio.timeout(5):
            answer = await composition.lane_client().ping(SurfaceName.CACHE)
        assert answer["backend"] == backend
        stop.set()
        assert await running == 0
    await composition.aclose()


class Unclosable(InMemoryAmqpClient):
    def __init__(self) -> None:
        super().__init__()
        self.asked = 0

    async def close(self) -> None:
        self.asked += 1
        raise OSError("gone")


async def test_aclose_closes_everything_once_even_when_a_close_fails() -> None:
    broker = Unclosable()
    composition = SurfaceComposition(
        config=_config(QUEUE),
        environ=QUEUE,
        clock=FakeClock(),
        logger=RecordingLogger(),
        amqp_factory=lambda _: broker,
    )
    composition.lane_client()
    await composition.aclose()
    await composition.aclose()
    assert broker.asked == 1


def test_composition_satisfies_its_interface() -> None:
    assert isinstance(_composition({}, Factories()), SurfaceCompositionInterface)
