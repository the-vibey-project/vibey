# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A surface lane client that records its calls and answers from a script."""

from __future__ import annotations

import asyncio
from collections.abc import Mapping
from dataclasses import replace
from typing import Self, cast

from tests.fakes.ledger_repository import InMemoryLedgerRepository
from tests.fakes.observability import RecordingLogger
from tests.fakes.projects import InMemoryProjectRepository
from tests.fakes.surface_records import (
    InMemorySurfaceDeadLetterRepository,
    InMemorySurfaceOperationRepository,
)
from tests.fakes.system import FakeClock
from vibey.bootstrap.engine.services.interfaces.surface_lane_resources_interface import (
    SurfaceLaneResourcesInterface,
)
from vibey.bootstrap.engine.services.surface_composition import SurfaceComposition
from vibey.domain.engine.models.surface_name import SurfaceName
from vibey.domain.engine.models.surfaces_config import SurfacesConfig
from vibey.domain.engine.services.surface_queue_names import SurfaceQueueNames
from vibey.infrastructure.bootstrap.services.in_memory_amqp_client import InMemoryAmqpClient
from vibey.infrastructure.bootstrap.services.in_memory_amqp_leases import InMemoryAmqpLeases
from vibey.infrastructure.engine.services.config_loader import ConfigLoader
from vibey.infrastructure.engine.services.in_memory_bus import InMemoryBus
from vibey.infrastructure.engine.services.interfaces.latency_recorder_interface import (
    LatencyRecorderInterface,
)
from vibey.infrastructure.engine.services.interfaces.surface_lane_client_interface import (
    SurfaceLaneClientInterface,
)


class RecordingSurfaceLaneClient(SurfaceLaneClientInterface):
    """Scripted answers are used in order and the last repeats; an exception is raised."""

    def __init__(self) -> None:
        self.calls: list[tuple[SurfaceName, str, dict[str, object], str | None]] = []
        self.script: dict[tuple[SurfaceName, str], list[object]] = {}
        self.closed = False

    async def call(
        self,
        surface: SurfaceName,
        operation: str,
        arguments: Mapping[str, object],
        *,
        idempotency_key: str | None = None,
    ) -> object:
        self.calls.append((surface, operation, dict(arguments), idempotency_key))
        answers = self.script.get((surface, operation))
        if not answers:
            return None
        answer = answers.pop(0) if len(answers) > 1 else answers[0]
        if isinstance(answer, BaseException):
            raise answer
        return answer

    async def ping(self, surface: SurfaceName) -> Mapping[str, object]:
        return {"surface": surface.value, "instance": "fake"}

    async def close(self) -> None:
        self.closed = True


class _LaneBroker(InMemoryAmqpClient):
    def unsettled(self) -> int:
        """Deliveries handed to a consumer and not yet acknowledged."""
        return len(self._unsettled)


class _OneBackend:
    """The direct factory of a lane that serves one already-built backend."""

    def __init__(self, backend: object) -> None:
        self._backend = backend

    def build(self, surface: SurfaceName) -> object:
        return self._backend

    def backend_name(self, surface: SurfaceName) -> str:
        return type(self._backend).__name__

    def is_real(self, surface: SurfaceName) -> bool:
        return False


class _LaneResources:
    def __init__(self) -> None:
        clock = FakeClock()
        self.ledger = InMemoryLedgerRepository()
        self.projects = InMemoryProjectRepository(clock=clock)
        self.surface_operations = InMemorySurfaceOperationRepository(clock)
        self.surface_dead_letters = InMemorySurfaceDeadLetterRepository(clock)


class InProcessSurfaceLane:
    """One surface's lane host over an in-memory broker, and the queued port that calls it."""

    SETTLE_SECONDS = 2.0

    def __init__(
        self, surface: SurfaceName, backend: object, *, settings: SurfacesConfig | None = None
    ) -> None:
        environ = {"VIBEY_SURFACES_TRANSPORT": "queue", "VIBEY_BUS_AMQP_URL": "amqp://memory/"}
        config = ConfigLoader.load_config_from_environment(environ)
        if settings is not None:
            config = replace(config, surfaces=replace(settings, transport="queue"))
        self._surface = surface
        self._broker = _LaneBroker()
        leases = InMemoryAmqpLeases()
        self._composition = SurfaceComposition(
            config=config,
            environ=environ,
            clock=FakeClock(),
            logger=RecordingLogger(),
            amqp_factory=lambda _: self._broker,
            leases_factory=lambda _: leases,
            direct=_OneBackend(backend),  # type: ignore[arg-type]
        )
        self._names = SurfaceQueueNames()
        self._stop = asyncio.Event()
        self._task: asyncio.Task[int] | None = None

    @property
    def port(self) -> object:
        selected = self._composition.select(InMemoryBus())
        return getattr(selected, self._surface.config_table)

    @property
    def stopped(self) -> bool:
        return self._task is not None and self._task.done()

    async def __aenter__(self) -> Self:
        resources = cast(SurfaceLaneResourcesInterface, _LaneResources())
        host = self._composition.host(self._surface, resources)
        self._task = asyncio.create_task(host.run(self._stop))
        async with asyncio.timeout(self.SETTLE_SECONDS):
            while not await self._broker.consumer_count(self._names.read_queue(self._surface)):
                await asyncio.sleep(0)
        return self

    async def __aexit__(self, *exc_info: object) -> None:
        self._stop.set()
        if self._task is not None:
            await self._task
        await self._composition.aclose()

    async def settled(self) -> None:
        """Wait until nothing is queued or in flight: a send lands after its call returns."""
        queues = (
            self._names.write_queue(self._surface),
            self._names.read_queue(self._surface),
        )
        async with asyncio.timeout(self.SETTLE_SECONDS):
            while self._broker.unsettled() or any(
                [await self._broker.queue_depth(queue) for queue in queues]
            ):
                await asyncio.sleep(0)


class RecordingLatencyRecorder(LatencyRecorderInterface):
    """Keeps each `(operation, seconds, error)` it is given."""

    def __init__(self) -> None:
        self.recorded: list[tuple[str, float, bool]] = []

    def record(self, operation: str, seconds: float, *, error: bool) -> None:
        self.recorded.append((operation, seconds, error))
