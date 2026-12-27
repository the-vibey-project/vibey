# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""One message aio-pika delivered, behind the family's delivery contract."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from functools import partial

from aio_pika import exceptions as amqp_exceptions
from aio_pika.abc import AbstractIncomingMessage

from vibey.infrastructure.bootstrap.models.amqp_properties import AmqpProperties
from vibey.infrastructure.bootstrap.services.heartbeat import Heartbeat
from vibey.infrastructure.bootstrap.services.interfaces.amqp_delivery_interface import (
    AmqpDeliveryInterface,
)


class AmqpDelivery(AmqpDeliveryInterface):
    """A broker delivery; each settle says whether it was the one that counted."""

    def __init__(self, message: AbstractIncomingMessage) -> None:
        self._message = message
        headers: dict[str, object] = dict(message.headers or {})
        count = headers.get("x-delivery-count")
        mode = message.delivery_mode
        self.body = message.body
        self.routing_key = message.routing_key or ""
        self.redelivered = bool(message.redelivered)
        self.delivery_count = count if isinstance(count, int) else 0
        self.properties = AmqpProperties(
            message_id=message.message_id,
            correlation_id=message.correlation_id,
            reply_to=message.reply_to,
            type=message.type,
            content_type=message.content_type or "application/json",
            delivery_mode=int(mode) if mode is not None else 2,
            priority=message.priority,
            headers=headers,
        )

    async def complete(self) -> bool:
        return await self._settle(self._message.ack)

    async def abandon(self) -> bool:
        # Not nack: from RabbitMQ 4.3 a nacked requeue does not count toward the delivery
        # limit, so a message abandoned that way is redelivered forever.
        return await self._settle(partial(self._message.reject, requeue=True))

    async def dead_letter(self) -> bool:
        return await self._settle(partial(self._message.reject, requeue=False))

    async def _settle(self, call: Callable[[], Awaitable[object]]) -> bool:
        if self._message.processed:
            return False
        try:
            await call()
        except (
            amqp_exceptions.MessageProcessError,
            amqp_exceptions.ChannelInvalidStateError,
        ):
            # The channel is gone, so the broker has already returned the message.
            return False
        Heartbeat.record_message_settled()
        return True
