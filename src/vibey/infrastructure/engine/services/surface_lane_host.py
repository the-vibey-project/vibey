# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The one consumer instance of a surface: its lease, its consumers, its ticks and its stop.

A second process stays a standby and consumes nothing. A lane that loses its lease exits
and lets the supervisor restart it: it never reclaims it (sub-doctrine 8.c, "a restart,
never a second copy"). Writes are taken one at a time, so they stay in order; reads run
concurrently up to ``read_prefetch``.
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable, Sequence
from typing import TYPE_CHECKING, Any, ClassVar

from vibey.domain.engine.services.interfaces.lane_capacity_tuning_interface import (
    LaneCapacityTuningInterface,
)
from vibey.infrastructure.engine.services.interfaces.lane_capacity_recorder_interface import (
    LaneCapacityRecorderInterface,
)
from vibey.infrastructure.engine.services.interfaces.surface_lane_host_interface import (
    SurfaceLaneHostInterface,
)

if TYPE_CHECKING:
    from vibey.application.engine.services.interfaces.logger_interface import LoggerInterface
    from vibey.domain.engine.models.surface_name import SurfaceName
    from vibey.domain.engine.models.surfaces_config import SurfacesConfig
    from vibey.domain.engine.services.interfaces.surface_queue_names_interface import (
        SurfaceQueueNamesInterface,
    )
    from vibey.infrastructure.bootstrap.services.interfaces.amqp_client_interface import (
        AmqpClientInterface,
    )
    from vibey.infrastructure.bootstrap.services.interfaces.amqp_delivery_interface import (
        AmqpDeliveryInterface,
    )
    from vibey.infrastructure.bootstrap.services.interfaces.amqp_lease_interface import (
        AmqpLeaseInterface,
    )
    from vibey.infrastructure.bootstrap.services.interfaces.amqp_leases_interface import (
        AmqpLeasesInterface,
    )
    from vibey.infrastructure.engine.services.interfaces.cache_lane_handler_interface import (
        CacheLaneHandlerInterface,
    )
    from vibey.infrastructure.engine.services.interfaces.surface_dead_letter_reconciler_interface import (  # noqa: E501
        SurfaceDeadLetterReconcilerInterface,
    )
    from vibey.infrastructure.engine.services.interfaces.surface_lane_meter_interface import (
        SurfaceLaneMeterInterface,
    )
    from vibey.infrastructure.engine.services.interfaces.surface_lane_topology_interface import (
        SurfaceLaneTopologyInterface,
    )
    from vibey.infrastructure.engine.services.interfaces.surface_request_dispatcher_interface import (  # noqa: E501
        SurfaceRequestDispatcherInterface,
    )


class SurfaceLaneHost(SurfaceLaneHostInterface):
    EXIT_OK: ClassVar[int] = 0
    EXIT_LEASE_LOST: ClassVar[int] = 3

    def __init__(
        self,
        *,
        surface: SurfaceName,
        client: AmqpClientInterface,
        leases: AmqpLeasesInterface,
        topology: SurfaceLaneTopologyInterface,
        names: SurfaceQueueNamesInterface,
        dispatcher: SurfaceRequestDispatcherInterface,
        reconciler: SurfaceDeadLetterReconcilerInterface,
        meter: SurfaceLaneMeterInterface,
        settings: SurfacesConfig,
        logger: LoggerInterface,
        backend: str,
        instance: str,
        cache: CacheLaneHandlerInterface | None = None,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
        capacity: LaneCapacityTuningInterface | None = None,
        capacity_recorder: LaneCapacityRecorderInterface | None = None,
    ) -> None:
        self._surface = surface
        self._client = client
        self._leases = leases
        self._topology = topology
        self._names = names
        self._dispatcher = dispatcher
        self._reconciler = reconciler
        self._meter = meter
        self._settings = settings
        self._logger = logger
        self._backend = backend
        self._instance = instance
        self._cache = cache
        self._sleep = sleep
        if (capacity is None) is not (capacity_recorder is None):
            raise ValueError("a lane that retunes must ledger its changes: pass both or neither")
        self._capacity = capacity
        self._capacity_recorder = capacity_recorder
        self._read_prefetch = settings.read_prefetch
        self._inflight: set[asyncio.Task[None]] = set()

    async def run(self, stop: asyncio.Event) -> int:
        lease = await self._acquire(stop)
        if lease is None:
            return self.EXIT_OK
        await self._topology.declare(self._surface)
        self._logger.info(
            "surface.lane.started",
            **self._who(),
            backend=self._backend,
            read_prefetch=self._settings.read_prefetch,
        )
        consumers = [
            await self._client.consume(
                self._names.write_queue(self._surface), prefetch=1, handler=self._take
            ),
            await self._client.consume(
                self._names.read_queue(self._surface),
                prefetch=self._settings.read_prefetch,
                handler=self._take,
            ),
        ]
        served = asyncio.Event()
        retuning = asyncio.ensure_future(self._retune_until(served, consumers))
        try:
            lease_lost = await self._serve(stop, lease)
        finally:
            # Told to finish, not cancelled: a retune is never cut between its two consumers.
            served.set()
            await retuning
        if lease_lost:
            self._logger.error(
                "surface.lane.lease_lost",
                **self._who(),
                action="exiting for the supervisor to restart; a lane never reclaims (8.c)",
            )
            await self._cancel(consumers)
            return self.EXIT_LEASE_LOST
        await self._cancel(consumers)
        left = await self._drain()
        await self._tick()
        # Unfinished work keeps the lease: it has no fencing token, so a successor admitted now
        # would write beside it. The broker frees it, and redelivers that work, when this
        # process's connection closes.
        if not left:
            try:
                await lease.release()
            except Exception as error:  # noqa: BLE001 -- the broker frees it when we disconnect
                self._failed("surface.lane.release_failed", error)
        self._logger.info(
            "surface.lane.stopped", **self._who(), in_flight_left=left, lease_released=not left
        )
        return self.EXIT_OK

    async def _acquire(self, stop: asyncio.Event) -> AmqpLeaseInterface | None:
        lock = self._names.lock_queue(self._surface)
        lease = await self._leases.acquire_exclusive(lock)
        if lease is None:
            self._logger.info("surface.lane.standby", **self._who())
        while lease is None and not stop.is_set():
            waiting: list[asyncio.Future[Any]] = [
                asyncio.ensure_future(self._sleep(self._settings.standby_poll_seconds)),
                asyncio.ensure_future(stop.wait()),
            ]
            await self._first(waiting)
            if not stop.is_set():
                lease = await self._leases.acquire_exclusive(lock)
        return lease

    async def _serve(self, stop: asyncio.Event, lease: AmqpLeaseInterface) -> bool:
        """Tick until told to stop or the lease is lost; true when it was lost."""
        stopping = asyncio.ensure_future(stop.wait())
        lost = asyncio.ensure_future(lease.wait_lost())
        try:
            while True:
                tick = asyncio.ensure_future(self._sleep(self._settings.reconcile_interval_seconds))
                try:
                    await asyncio.wait({stopping, lost, tick}, return_when=asyncio.FIRST_COMPLETED)
                finally:
                    tick.cancel()
                if lost.done():
                    return True
                if stopping.done():
                    return False
                await self._tick()
        finally:
            stopping.cancel()
            lost.cancel()

    async def _retune_until(self, served: asyncio.Event, consumers: list[str]) -> None:
        """Retune the read capacity on its own period until the lane stops serving."""
        if self._capacity is None or self._capacity_recorder is None:
            return
        finished = asyncio.ensure_future(served.wait())
        try:
            while True:
                period = asyncio.ensure_future(self._sleep(self._settings.lane_retune_seconds))
                try:
                    await asyncio.wait({finished, period}, return_when=asyncio.FIRST_COMPLETED)
                finally:
                    period.cancel()
                if finished.done():
                    return
                try:
                    await self._retune(self._capacity, self._capacity_recorder, consumers)
                except Exception as error:  # noqa: BLE001 -- the next period tries again
                    self._failed("surface.lane.retune_failed", error)
        finally:
            finished.cancel()

    async def _retune(
        self,
        capacity: LaneCapacityTuningInterface,
        recorder: LaneCapacityRecorderInterface,
        consumers: list[str],
    ) -> None:
        """Move the read consumer's prefetch, never the write consumer's (8.f)."""
        latencies = self._meter.take_read_latencies()
        before = self._read_prefetch
        after = capacity.next_prefetch(current=before, read_latencies=latencies)
        if after == before:
            return
        # The new consumer first, so reads are never left without one.
        old, consumers[1] = (
            consumers[1],
            await self._client.consume(
                self._names.read_queue(self._surface), prefetch=after, handler=self._take
            ),
        )
        self._read_prefetch = after
        await self._cancel([old])
        await recorder.record(
            self._surface,
            before=before,
            after=after,
            p95_seconds=capacity.p95(latencies),
            samples=len(latencies),
        )

    async def _first(self, waiting: Sequence[asyncio.Future[Any]]) -> None:
        try:
            await asyncio.wait(waiting, return_when=asyncio.FIRST_COMPLETED)
        finally:
            for future in waiting:
                future.cancel()

    async def _take(self, delivery: AmqpDeliveryInterface) -> None:
        """Start the work and return at once, so the reads run concurrently."""
        task = asyncio.create_task(self._handle(delivery))
        self._inflight.add(task)
        task.add_done_callback(self._inflight.discard)

    async def _handle(self, delivery: AmqpDeliveryInterface) -> None:
        try:
            await self._dispatcher.handle(delivery)
        except Exception as error:  # noqa: BLE001 -- an unsettled write would stop the queue
            self._failed("surface.lane.delivery_failed", error)
            try:
                await delivery.abandon()
            except Exception as again:  # noqa: BLE001 -- the broker redelivers it on close
                self._failed("surface.lane.abandon_failed", again)

    async def _cancel(self, consumers: Sequence[str]) -> None:
        for tag in consumers:
            try:
                await self._client.cancel(tag)
            except Exception as error:  # noqa: BLE001 -- a lost connection has no consumers
                self._failed("surface.lane.cancel_failed", error)

    async def _drain(self) -> int:
        """Wait out the grace; what is unfinished stays unsettled, for the next instance."""
        if not self._inflight:
            return 0
        _, unfinished = await asyncio.wait(
            set(self._inflight), timeout=self._settings.drain_grace_seconds
        )
        return len(unfinished)

    async def _tick(self) -> None:
        surface = self._surface
        queues = {
            "write": self._names.write_queue(surface),
            "read": self._names.read_queue(surface),
            "dead": self._names.dead_queue(surface),
        }
        try:
            await self._reconciler.drain()
        except Exception as error:  # noqa: BLE001 -- the next tick tries again
            self._failed("surface.lane.tick_failed", error)
        try:
            await self._meter.flush(self._client, queues, self._cache)
        except Exception as error:  # noqa: BLE001 -- a measurement never stops the lane
            self._failed("surface.lane.tick_failed", error)

    def _failed(self, event: str, error: Exception) -> None:
        # The type only: a surface error's text can carry its credentials.
        self._logger.error(event, **self._who(), error=type(error).__name__)

    def _who(self) -> dict[str, str]:
        return {"surface": self._surface.value, "instance": self._instance}
