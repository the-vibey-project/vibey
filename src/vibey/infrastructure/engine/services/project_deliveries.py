# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The deliveries one worker holds from its project's queue (ADR-0044 sections 5 and 11).

In the RabbitMQ backend the broker's lease is a delivery kept unacknowledged while its job
runs. Deliveries are pushed, buffered until a worker claims one, held against the job, and
acked when it finishes. On shutdown the ones nobody claimed go back to the queue at once
(ADR-0025, ADR-0026)."""

from __future__ import annotations

import asyncio
from collections import deque
from datetime import timedelta
from uuid import UUID

from vibey.infrastructure.bootstrap.services.interfaces.amqp_client_interface import (
    AmqpClientInterface,
)
from vibey.infrastructure.bootstrap.services.interfaces.amqp_delivery_interface import (
    AmqpDeliveryInterface,
)
from vibey.infrastructure.engine.services.interfaces.project_deliveries_interface import (
    ProjectDeliveriesInterface,
)
from vibey.infrastructure.engine.services.interfaces.rabbit_mq_job_topology_interface import (
    RabbitMqJobTopologyInterface,
)


class ProjectDeliveries(ProjectDeliveriesInterface):
    """Buffers one project's pushed deliveries and keeps those held as job leases."""

    def __init__(
        self,
        client: AmqpClientInterface,
        topology: RabbitMqJobTopologyInterface,
        *,
        prefetch: int = 1,
    ) -> None:
        self._client = client
        self._topology = topology
        self._project: UUID | None = None
        self._tag: str | None = None
        self._stopped = False
        self._lock = asyncio.Lock()
        self._buffered: deque[AmqpDeliveryInterface] = deque()
        self._arrived = asyncio.Event()
        self._held: dict[UUID, list[AmqpDeliveryInterface]] = {}
        self.set_prefetch(prefetch)

    def set_prefetch(self, n: int) -> None:
        if self._project is not None:
            raise RuntimeError("prefetch is set before the consumer starts")
        if n < 1:
            raise ValueError("prefetch must be at least 1")
        self._prefetch = n

    async def ensure_started(self, project_id: UUID) -> None:
        async with self._lock:
            if self._project not in (None, project_id):
                raise RuntimeError(f"a worker serves one project, and this one has {self._project}")
            if self._stopped or self._tag is not None:
                return
            queue = await self._topology.declare_project(project_id)
            # Named first, so a delivery pushed during `consume` finds prefetch already fixed.
            self._project = project_id
            try:
                self._tag = await self._client.consume(
                    queue, prefetch=self._prefetch, handler=self._receive
                )
            except BaseException:
                self._project = None
                raise

    async def _receive(self, delivery: AmqpDeliveryInterface) -> None:
        if self._stopped:  # pushed while the consumer was being cancelled
            await delivery.abandon()
            return
        self._buffered.append(delivery)
        self._arrived.set()

    def next_buffered(self) -> AmqpDeliveryInterface | None:
        if not self._buffered:
            return None
        delivery = self._buffered.popleft()
        if not self._buffered:
            self._arrived.clear()
        return delivery

    async def wait_buffered(self, timeout: timedelta) -> bool:
        try:
            async with asyncio.timeout(timeout.total_seconds()):
                await self._arrived.wait()
        except TimeoutError:
            return False
        return True

    def hold(self, job_id: UUID, delivery: AmqpDeliveryInterface) -> None:
        # At-least-once: a job can arrive twice. Every copy is kept, so none is left
        # unsettled taking a prefetch slot.
        self._held.setdefault(job_id, []).append(delivery)

    async def settle_held(self, job_id: UUID) -> bool:
        held = self._held.get(job_id)
        if held is None:
            return False
        for delivery in held:
            await delivery.complete()
        del self._held[job_id]  # after the acks, so one that raised is tried again
        return True

    async def stop(self) -> int:
        async with self._lock:
            self._stopped = True
            if self._tag is not None:
                await self._client.cancel(self._tag)
                self._tag = None
            returned = 0
            while (delivery := self.next_buffered()) is not None:
                returned += await delivery.abandon()
            return returned
