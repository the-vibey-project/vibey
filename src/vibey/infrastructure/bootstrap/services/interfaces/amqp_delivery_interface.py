# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""One delivered message: interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.bootstrap.models.amqp_properties import AmqpProperties


@runtime_checkable
class AmqpDeliveryInterface(Protocol):
    """A delivery that is settled exactly once; each settle says whether it was the one."""

    body: bytes
    properties: AmqpProperties
    routing_key: str
    redelivered: bool
    delivery_count: int  # the x-delivery-count header, 0 when absent

    async def complete(self) -> bool:
        """basic.ack: the message is done."""
        ...

    async def abandon(self) -> bool:
        """basic.reject(requeue=True): give the message back, counted toward its limit."""
        ...

    async def dead_letter(self) -> bool:
        """basic.reject(requeue=False): send the message to the dead-letter exchange."""
        ...
