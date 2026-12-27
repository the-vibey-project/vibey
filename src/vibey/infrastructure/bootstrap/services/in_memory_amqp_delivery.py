# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A delivery from the in-memory broker."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import replace

from vibey.infrastructure.bootstrap.models._stored_amqp_message import _StoredAmqpMessage
from vibey.infrastructure.bootstrap.services.interfaces.in_memory_amqp_delivery_interface import (
    InMemoryAmqpDeliveryInterface,
)


class InMemoryAmqpDelivery(InMemoryAmqpDeliveryInterface):
    """What the broker handed out. The broker alone knows whether it is still unsettled."""

    def __init__(
        self,
        message: _StoredAmqpMessage,
        settle: Callable[[InMemoryAmqpDelivery, str], Awaitable[bool]],
    ) -> None:
        self._settle = settle
        self.body = message.body
        self.routing_key = message.routing_key
        self.delivery_count = message.count
        self.redelivered = message.count >= 1
        self.properties = message.properties
        if self.redelivered:
            headers = {**message.properties.headers, "x-delivery-count": message.count}
            self.properties = replace(message.properties, headers=headers)

    async def complete(self) -> bool:
        return await self._settle(self, "complete")

    async def abandon(self) -> bool:
        return await self._settle(self, "abandon")

    async def dead_letter(self) -> bool:
        return await self._settle(self, "dead_letter")
