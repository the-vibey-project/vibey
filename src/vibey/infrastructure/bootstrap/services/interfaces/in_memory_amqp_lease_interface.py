# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `InMemoryAmqpLease` offers beyond the port."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from vibey.infrastructure.bootstrap.services.interfaces.amqp_lease_interface import (
    AmqpLeaseInterface,
)


@runtime_checkable
class InMemoryAmqpLeaseInterface(AmqpLeaseInterface, Protocol):
    def simulate_loss(self) -> None:
        """Lose the lease, as a dropped connection deletes an exclusive queue."""
        ...
