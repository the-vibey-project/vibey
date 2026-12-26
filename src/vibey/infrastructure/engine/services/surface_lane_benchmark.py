# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What a cache read costs, directly and through its lane (#1020, ADR-0047 section 10).

The queued modes run the lane's own parts in this process: client, broker, dispatcher and
cache handler. Their queues are under a prefix of their own, never a real lane's, and are
deleted afterwards.
"""

from __future__ import annotations

import asyncio
import os
import platform
import time
import uuid
from collections.abc import AsyncIterator, Awaitable, Callable, Sequence
from contextlib import asynccontextmanager
from dataclasses import replace
from typing import Final

from vibey.application.engine.services.interfaces.clock_interface import ClockInterface
from vibey.domain.engine.models.surface_name import SurfaceName
from vibey.domain.engine.models.surfaces_config import SurfacesConfig
from vibey.domain.engine.services.interfaces.surface_queue_names_interface import (
    SurfaceQueueNamesInterface,
)
from vibey.domain.engine.services.surface_queue_names import SurfaceQueueNames
from vibey.infrastructure.bootstrap.services.interfaces.amqp_client_interface import (
    AmqpClientInterface,
)
from vibey.infrastructure.bootstrap.services.interfaces.amqp_delivery_interface import (
    AmqpDeliveryInterface,
)
from vibey.infrastructure.engine.services.cache_lane_handler import CacheLaneHandler
from vibey.infrastructure.engine.services.interfaces.pipelined_redis_cache_interface import (
    PipelinedRedisCacheInterface,
)
from vibey.infrastructure.engine.services.interfaces.redis_cache_adapter_interface import (
    RedisCacheAdapterInterface,
)
from vibey.infrastructure.engine.services.interfaces.surface_lane_benchmark_interface import (
    SurfaceLaneBenchmarkInterface,
)
from vibey.infrastructure.engine.services.queued_cache import QueuedCache
from vibey.infrastructure.engine.services.surface_benchmark_logger import SurfaceBenchmarkLogger
from vibey.infrastructure.engine.services.surface_benchmark_recorder import (
    SurfaceBenchmarkRecorder,
)
from vibey.infrastructure.engine.services.surface_caller_scope import SurfaceCallerScope
from vibey.infrastructure.engine.services.surface_lane_client import SurfaceLaneClient
from vibey.infrastructure.engine.services.surface_lane_meter import SurfaceLaneMeter
from vibey.infrastructure.engine.services.surface_lane_topology import SurfaceLaneTopology
from vibey.infrastructure.engine.services.surface_reply_router import SurfaceReplyRouter
from vibey.infrastructure.engine.services.surface_request_dispatcher import (
    SurfaceRequestDispatcher,
)


class SurfaceLaneBenchmark(SurfaceLaneBenchmarkInterface):
    DIRECT: Final = "direct"
    PIPELINED: Final = "pipelined"
    QUEUE_HIT: Final = "queue-hit"
    QUEUE_MISS: Final = "queue-miss"
    MODES: Final = (DIRECT, PIPELINED, QUEUE_HIT, QUEUE_MISS)
    KEY: Final = "vibey.surface-lane-benchmark"
    VALUE: Final = "x" * 64

    def __init__(
        self,
        *,
        amqp: AmqpClientInterface,
        direct_cache: RedisCacheAdapterInterface,
        pipelined: PipelinedRedisCacheInterface,
        wall_clock: ClockInterface,
        clock: Callable[[], float] = time.perf_counter,
        settings: SurfacesConfig | None = None,
        names: SurfaceQueueNamesInterface | None = None,
    ) -> None:
        self._amqp = amqp
        self._direct = direct_cache
        self._pipelined = pipelined
        self._wall = wall_clock
        self._clock = clock
        self._settings = SurfacesConfig() if settings is None else settings
        self._names = names or SurfaceQueueNames(f"bench-{uuid.uuid4().hex[:12]}")

    async def run(
        self,
        *,
        operations: int,
        warmup: int,
        concurrency: Sequence[int],
        modes: Sequence[str] = MODES,
    ) -> dict[str, object]:
        if operations < 1 or warmup < 0 or not concurrency or min(concurrency) < 1:
            raise ValueError("operations and concurrency must be positive, and warmup >= 0")
        unknown = sorted(set(modes) - set(self.MODES))
        if unknown:
            raise ValueError(f"unknown benchmark modes: {', '.join(unknown)}")
        await self._direct.set(self.KEY, self.VALUE)
        try:
            measured: dict[str, dict[str, object]] = {}
            for mode in modes:
                measured[mode] = {}
                for width in concurrency:
                    async with self._reader(mode) as get:
                        await self._issue(get, warmup, width)
                        started = self._clock()
                        took = await self._issue(get, operations, width)
                        elapsed = self._clock() - started
                    measured[mode][str(width)] = self._cell(took, elapsed)
            return {
                "measured_at": self._wall.now().isoformat(),
                "platform": platform.platform(),
                "machine": platform.machine(),
                "python": platform.python_version(),
                "cache_server": await self._direct.server_version(),
                "operations": operations,
                "warmup": warmup,
                "modes": measured,
            }
        finally:
            await self._direct.delete(self.KEY)

    @asynccontextmanager
    async def _reader(self, mode: str) -> AsyncIterator[Callable[[str], Awaitable[str | None]]]:
        if mode == self.DIRECT:
            yield self._direct.get
        elif mode == self.PIPELINED:
            yield self._pipelined.get
        else:
            async with self._lane(memo=mode == self.QUEUE_HIT) as cache:
                yield cache.get

    @asynccontextmanager
    async def _lane(self, *, memo: bool) -> AsyncIterator[QueuedCache]:
        """A cache lane and its caller, both in this process, on queues of their own."""
        surface = SurfaceName.CACHE
        settings = replace(self._settings, cache=replace(self._settings.cache, memo=memo))
        logger = SurfaceBenchmarkLogger()
        instance = f"benchmark:{os.getpid()}"
        topology = SurfaceLaneTopology(self._amqp, self._names, settings)
        dispatcher = SurfaceRequestDispatcher(
            surface=surface,
            client=self._amqp,
            names=self._names,
            executor=CacheLaneHandler(cache=self._pipelined, settings=settings, clock=self._wall),
            guarded=None,
            recorder=SurfaceBenchmarkRecorder(),
            meter=SurfaceLaneMeter(
                surface=surface, instance=instance, logger=logger, clock=self._wall
            ),
            clock=self._wall,
            logger=logger,
            instance=instance,
            backend=type(self._pipelined).__name__,
            started_at=self._wall.now(),
        )
        client = SurfaceLaneClient(
            client=self._amqp,
            topology=topology,
            router=SurfaceReplyRouter(self._amqp, logger=logger),
            names=self._names,
            settings=settings,
            clock=self._wall,
            caller=SurfaceCallerScope(process=instance),
        )
        handling: set[asyncio.Task[None]] = set()

        async def take(delivery: AmqpDeliveryInterface) -> None:
            # Returns at once, as the lane host does, so reads run concurrently.
            task = asyncio.create_task(dispatcher.handle(delivery))
            handling.add(task)
            task.add_done_callback(handling.discard)

        try:
            await topology.declare(surface)
            tag = await self._amqp.consume(
                self._names.read_queue(surface), prefetch=settings.read_prefetch, handler=take
            )
            try:
                yield QueuedCache(client)
            finally:
                await self._amqp.cancel(tag)
                await asyncio.gather(*handling)
        finally:
            await client.close()
            for queue in (
                self._names.write_queue(surface),
                self._names.read_queue(surface),
                self._names.dead_queue(surface),
            ):
                await self._amqp.delete_queue(queue)
            for exchange in (self._names.request_exchange(), self._names.dead_exchange()):
                await self._amqp.delete_exchange(exchange)

    async def _issue(
        self, get: Callable[[str], Awaitable[str | None]], count: int, width: int
    ) -> list[float]:
        """`count` reads by `width` concurrent tasks; the seconds each one took."""
        remaining = iter(range(count))
        took: list[float] = []

        async def worker() -> None:
            for _ in remaining:
                started = self._clock()
                await get(self.KEY)
                took.append(self._clock() - started)

        await asyncio.gather(*(worker() for _ in range(width)))
        return took

    def _cell(self, took: list[float], elapsed: float) -> dict[str, float]:
        ordered = sorted(took)

        def rank(percent: int) -> float:
            """Nearest rank: the smallest sample at least `percent` of them do not exceed."""
            return round(ordered[-(-percent * len(ordered) // 100) - 1] * 1000, 3)

        return {
            "p50_ms": rank(50),
            "p95_ms": rank(95),
            "p99_ms": rank(99),
            "ops_per_second": round(len(took) / max(elapsed, 1e-9), 3),
        }
