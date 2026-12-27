# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What a surface lane does with one delivery."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.bootstrap.services.interfaces.amqp_delivery_interface import (
        AmqpDeliveryInterface,
    )


@runtime_checkable
class SurfaceRequestDispatcherInterface(Protocol):
    async def handle(self, delivery: AmqpDeliveryInterface) -> None:
        """Carry one delivery through to its settle."""
        ...

    def active(self) -> int:
        """How many requests are executing."""
        ...
