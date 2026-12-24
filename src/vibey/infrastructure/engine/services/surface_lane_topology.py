# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The broker objects of one surface lane (ADR-0047 §4), declared by code from keys.

Writes go to a quorum queue. Reads go to a classic queue of transient messages, because a
quorum queue commits every message to its log before delivering it: a disk write on the read
path. The client and the lane both declare all of it, so a request published before its lane
ever started still routes, and waits.
"""

from __future__ import annotations

from vibey.domain.engine.models.surface_name import SurfaceName
from vibey.domain.engine.models.surfaces_config import SurfacesConfig
from vibey.domain.engine.services.interfaces.surface_queue_names_interface import (
    SurfaceQueueNamesInterface,
)
from vibey.infrastructure.bootstrap.services.interfaces.amqp_client_interface import (
    AmqpClientInterface,
)
from vibey.infrastructure.engine.services.interfaces.surface_lane_topology_interface import (
    SurfaceLaneTopologyInterface,
)


class SurfaceLaneTopology(SurfaceLaneTopologyInterface):
    """Declares a surface's objects and remembers which surfaces it has done."""

    def __init__(
        self,
        client: AmqpClientInterface,
        names: SurfaceQueueNamesInterface,
        settings: SurfacesConfig,
    ) -> None:
        self._client = client
        self._names = names
        self._settings = settings
        self._declared: set[SurfaceName] = set()

    def write_arguments(self, surface: SurfaceName) -> dict[str, object]:
        return {
            "x-queue-type": "quorum",
            "x-single-active-consumer": True,
            "x-delivery-limit": self._settings.delivery_limit,
            "x-dead-letter-exchange": self._names.dead_exchange(),
            "x-dead-letter-strategy": "at-least-once",
            "x-overflow": "reject-publish",
            "x-max-length": self._settings.write_max_length,
            "x-consumer-timeout": self._settings.consumer_timeout_seconds * 1000,
        }

    def read_arguments(self, surface: SurfaceName) -> dict[str, object]:
        return {
            "x-queue-type": "classic",
            "x-single-active-consumer": True,
            "x-dead-letter-exchange": self._names.dead_exchange(),
            "x-overflow": "reject-publish",
            "x-max-length": self._settings.read_max_length,
        }

    def dead_arguments(self) -> dict[str, object]:
        # Unlimited: this queue has no dead-letter exchange, so the default limit of 20
        # would delete evidence that could not be written down yet.
        return {"x-queue-type": "quorum", "x-delivery-limit": -1}

    async def declare(self, surface: SurfaceName) -> None:
        if surface in self._declared:
            return
        requests, dead = self._names.request_exchange(), self._names.dead_exchange()
        await self._client.declare_exchange(requests, "topic")
        await self._client.declare_exchange(dead, "direct")
        keys = (self._names.write_key(surface), self._names.read_key(surface))
        lanes = (
            (self._names.write_queue(surface), self.write_arguments(surface), keys[0]),
            (self._names.read_queue(surface), self.read_arguments(surface), keys[1]),
        )
        for queue, arguments, key in lanes:
            await self._client.declare_queue(queue, arguments=arguments)
            await self._client.bind(queue, requests, key)
        buried = self._names.dead_queue(surface)
        await self._client.declare_queue(buried, arguments=self.dead_arguments())
        for key in keys:  # a dead letter keeps its routing key
            await self._client.bind(buried, dead, key)
        self._declared.add(surface)
