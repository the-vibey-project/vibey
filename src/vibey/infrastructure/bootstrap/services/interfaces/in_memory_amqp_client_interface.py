# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `InMemoryAmqpClient` offers beyond the port: the hooks tests drive."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

from vibey.infrastructure.bootstrap.services.interfaces.amqp_client_interface import (
    AmqpClientInterface,
)

if TYPE_CHECKING:
    from vibey.infrastructure.bootstrap.models.amqp_properties import AmqpProperties


@runtime_checkable
class InMemoryAmqpClientInterface(AmqpClientInterface, Protocol):
    published: list[tuple[str, str, bytes, AmqpProperties]]
    dropped: list[tuple[str, str, bytes, AmqpProperties]]
    """The unconfirmed publishes that reached no queue."""

    async def simulate_channel_close(self, tag: str) -> None:
        """Return a consumer's unsettled deliveries to their queue and remove it."""
        ...

    async def expire(self, queue: str) -> None:
        """Dead-letter every message waiting in a queue that has a TTL, without sleeping."""
        ...
