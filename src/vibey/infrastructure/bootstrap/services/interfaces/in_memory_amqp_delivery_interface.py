# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `InMemoryAmqpDelivery` offers."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from vibey.infrastructure.bootstrap.services.interfaces.amqp_delivery_interface import (
    AmqpDeliveryInterface,
)


@runtime_checkable
class InMemoryAmqpDeliveryInterface(AmqpDeliveryInterface, Protocol):
    """The in-memory delivery adds nothing to the port."""
