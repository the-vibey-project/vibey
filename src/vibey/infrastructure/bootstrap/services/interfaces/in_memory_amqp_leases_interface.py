# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `InMemoryAmqpLeases` offers beyond the port."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from vibey.infrastructure.bootstrap.services.interfaces.amqp_leases_interface import (
    AmqpLeasesInterface,
)
from vibey.infrastructure.bootstrap.services.interfaces.in_memory_amqp_lease_interface import (
    InMemoryAmqpLeaseInterface,
)


@runtime_checkable
class InMemoryAmqpLeasesInterface(AmqpLeasesInterface, Protocol):
    def holder(self, name: str) -> InMemoryAmqpLeaseInterface | None:
        """The lease that holds ``name`` now, if any."""
        ...
