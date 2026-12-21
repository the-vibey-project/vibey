# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""One consumer of the in-memory broker."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from vibey.infrastructure.bootstrap.services.interfaces.amqp_delivery_interface import (
        AmqpDeliveryInterface,
    )


@dataclass
class _AmqpConsumerState:
    queue: str
    prefetch: int
    handler: Callable[[AmqpDeliveryInterface], Awaitable[None]]
