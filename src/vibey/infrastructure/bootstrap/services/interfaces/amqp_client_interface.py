# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The AMQP client every queue, loop and surface lane shares."""

from __future__ import annotations

from collections.abc import Awaitable, Callable, Mapping
from typing import TYPE_CHECKING, Protocol, runtime_checkable

from vibey.infrastructure.bootstrap.services.interfaces.amqp_delivery_interface import (
    AmqpDeliveryInterface,
)

if TYPE_CHECKING:
    from vibey.infrastructure.bootstrap.models.amqp_properties import AmqpProperties


@runtime_checkable
class AmqpClientInterface(Protocol):
    async def connect(self) -> None:
        """Open the connection; a closed client is reopened."""
        ...

    async def close(self) -> None:
        """Close the connection; unsettled deliveries return to their queues."""
        ...

    async def declare_exchange(self, name: str, kind: str) -> None:
        """Declare a durable ``direct``, ``topic`` or ``fanout`` exchange."""
        ...

    async def declare_queue(
        self,
        name: str,
        *,
        arguments: Mapping[str, object] | None = None,
        durable: bool = True,
        exclusive: bool = False,
        auto_delete: bool = False,
    ) -> str:
        """Declare a queue and return its real name; ``""`` asks for a server-named one."""
        ...

    async def bind(self, queue: str, exchange: str, routing_key: str) -> None:
        """Route ``exchange`` messages matching ``routing_key`` to ``queue``."""
        ...

    async def delete_queue(self, name: str) -> None:
        """Delete a queue and whatever is in it; one that is not there is not an error."""
        ...

    async def delete_exchange(self, name: str) -> None:
        """Delete an exchange; one that is not there is not an error."""
        ...

    async def publish(
        self,
        exchange: str,
        routing_key: str,
        body: bytes,
        properties: AmqpProperties,
        *,
        mandatory: bool = True,
        confirm: bool = True,
    ) -> None:
        """Publish one message; a mandatory one that routes nowhere raises.

        ``confirm=False`` returns once the frame is handed to the connection and never reports
        routing; it requires ``mandatory=False``. ``exchange=""`` is the AMQP default exchange,
        which routes to the queue named ``routing_key``."""
        ...

    async def consume(
        self,
        queue: str,
        *,
        prefetch: int,
        handler: Callable[[AmqpDeliveryInterface], Awaitable[None]],
        exclusive: bool = False,
    ) -> str:
        """Push messages to ``handler``, at most ``prefetch`` unsettled; return the consumer tag.

        With ``exclusive``, at most one exclusive consumer of ``queue`` is active across all
        clients, and ``AmqpExclusiveConsumerRefused`` is raised when the queue already has one
        or any other consumer. It does not stop a plain consumer added afterwards. A client
        that loses the queue's lock while disconnected cannot finish reconnecting, and so
        neither consumes nor publishes, until the lock is free again."""
        ...

    async def consumer_count(self, queue: str) -> int | None:
        """How many consumers are active on ``queue``, or ``None`` when it does not exist."""
        ...

    async def queue_depth(self, queue: str) -> int | None:
        """How many messages are ready in ``queue``, delivered and unsettled ones excluded, or
        ``None`` when it does not exist."""
        ...

    async def cancel(self, tag: str) -> None:
        """Stop pushing to a consumer."""
        ...

    async def get(self, queue: str) -> AmqpDeliveryInterface | None:
        """basic.get without auto-ack: the head message, or ``None``."""
        ...
