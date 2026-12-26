# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The broker objects of the job queue (ADR-0044 section 2), declared by code from keys.

Every name comes from `QueueNames` and every number from `[queue.rabbitmq]` (12.c). The
loop-service run topology is not declared here.
"""

from __future__ import annotations

import asyncio
from uuid import UUID

from vibey.domain.engine.models.queue_rabbit_mq_config import QueueRabbitMqConfig
from vibey.domain.engine.services.interfaces.queue_names_interface import QueueNamesInterface
from vibey.infrastructure.bootstrap.services.interfaces.amqp_client_interface import (
    AmqpClientInterface,
)
from vibey.infrastructure.engine.services.interfaces.rabbit_mq_job_topology_interface import (
    RabbitMqJobTopologyInterface,
)


class RabbitMqJobTopology(RabbitMqJobTopologyInterface):
    """Declares the job queue's objects and remembers what it has done."""

    def __init__(
        self,
        client: AmqpClientInterface,
        names: QueueNamesInterface,
        settings: QueueRabbitMqConfig,
    ) -> None:
        self._client = client
        self._names = names
        self._settings = settings
        self._lock = asyncio.Lock()
        self._base_declared = False
        self._projects: set[UUID] = set()

    async def declare_base(self) -> None:
        async with self._lock:
            if self._base_declared:
                return
            jobs, waiting = self._names.jobs_exchange(), self._names.wait_exchange()
            dead, buried = self._names.dead_exchange(), self._names.dead_queue()
            await self._client.declare_exchange(jobs, "topic")
            await self._client.declare_exchange(waiting, "topic")
            await self._client.declare_exchange(dead, "fanout")
            # Unlimited: this queue has no dead-letter exchange, so the default limit of 20
            # would delete poison pointers that were never parked.
            await self._client.declare_queue(
                buried, arguments={"x-queue-type": "quorum", "x-delivery-limit": -1}
            )
            await self._client.bind(buried, dead, "")
            for tier in self._settings.wait_tiers_seconds:
                queue = self._names.wait_queue(tier)
                await self._client.declare_queue(
                    queue,
                    arguments={
                        "x-queue-type": "classic",
                        "x-message-ttl": tier * 1000,
                        "x-dead-letter-exchange": jobs,
                    },
                )
                await self._client.bind(queue, waiting, self._names.wait_binding(tier))
            # Set last, so a start that failed part way declares everything again.
            self._base_declared = True

    def project_arguments(self) -> dict[str, object]:
        return {
            "x-queue-type": "quorum",
            "x-delivery-limit": self._settings.delivery_limit,
            "x-dead-letter-exchange": self._names.dead_exchange(),
            "x-dead-letter-strategy": "at-least-once",
            "x-overflow": "reject-publish",
            "x-consumer-timeout": self._settings.consumer_timeout_seconds * 1000,
        }

    async def declare_project(self, project_id: UUID) -> str:
        queue = self._names.project_queue(project_id)
        if project_id in self._projects:
            return queue
        await self.declare_base()
        await self._client.declare_queue(queue, arguments=self.project_arguments())
        for key in self._names.project_bindings(project_id):
            await self._client.bind(queue, self._names.jobs_exchange(), key)
        self._projects.add(project_id)
        return queue
