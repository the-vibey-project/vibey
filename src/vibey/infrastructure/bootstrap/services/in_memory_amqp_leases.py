# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The exclusive lease in memory.

It exists because the family had no one-owner primitive: ``x-single-active-consumer`` is per
queue, and a surface lane owns two queues (ADR-0047 §1). ``AmqpClient`` is a separate
contract, so the two never have to change together.
"""

from __future__ import annotations

from vibey.infrastructure.bootstrap.services.in_memory_amqp_lease import InMemoryAmqpLease
from vibey.infrastructure.bootstrap.services.interfaces.in_memory_amqp_leases_interface import (
    InMemoryAmqpLeasesInterface,
)


class InMemoryAmqpLeases(InMemoryAmqpLeasesInterface):
    """Two "processes" share one of these, as two connections share one broker."""

    def __init__(self) -> None:
        self._holders: dict[str, InMemoryAmqpLease] = {}

    async def acquire_exclusive(self, name: str) -> InMemoryAmqpLease | None:
        if not name:
            raise ValueError("a lease needs a name")
        if name in self._holders:  # a released or lost lease is already gone from here
            return None
        lease = self._holders[name] = InMemoryAmqpLease(name, self._forget)
        return lease

    async def close(self) -> None:
        for lease in list(self._holders.values()):
            await lease.release()

    def holder(self, name: str) -> InMemoryAmqpLease | None:
        return self._holders.get(name)

    def _forget(self, lease: InMemoryAmqpLease) -> None:
        # Only its own entry: a late release must not evict whoever holds the name now.
        if self._holders.get(lease.name) is lease:
            del self._holders[lease.name]
