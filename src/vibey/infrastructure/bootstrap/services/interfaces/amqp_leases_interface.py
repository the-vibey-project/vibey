# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Where exclusive leases are taken."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from vibey.infrastructure.bootstrap.services.interfaces.amqp_lease_interface import (
    AmqpLeaseInterface,
)


@runtime_checkable
class AmqpLeasesInterface(Protocol):
    async def acquire_exclusive(self, name: str) -> AmqpLeaseInterface | None:
        """Take ``name``, or return ``None`` when another holder owns it. Never blocks and
        never retries."""
        ...

    async def close(self) -> None:
        """Release every lease this object acquired."""
        ...
