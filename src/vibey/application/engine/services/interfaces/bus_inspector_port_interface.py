# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""Queue reaping's seams (ADR-0056): what reads the broker, what reaps and records against
PostgreSQL, and the one service every entry point reaps through.

Mirrors `vibey/application/queue_reaper.py` (ADR-0016). Interfaces declare; they never
consume.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.dead_letter_peek import DeadLetterPeek
    from vibey.domain.engine.models.policy_outcome import PolicyOutcome
    from vibey.domain.engine.models.queue_depth import QueueDepth
    from vibey.domain.engine.services.interfaces.broker_policy_interface import (
        BrokerPolicyInterface,
    )


@runtime_checkable
class BusInspectorPortInterface(Protocol):
    """Reads a broker without taking anything off it, and reconciles vibey's policy onto it.

    Every read is a measurement; none consumes a message. The in-memory bus and the
    RabbitMQ management API implement it with the same semantics.
    """

    async def depths(self) -> tuple[QueueDepth, ...]:
        """Every queue on the vhost, measured once. `owned` and `dead_letter` are left
        False: whether vibey owns a queue is the policy's call, not the broker's."""
        ...

    async def peek_dead_letters(self, queue: str, *, limit: int) -> DeadLetterPeek:
        """Up to `limit` messages off the head of `queue`, each returned to it: read,
        never removed. The peek says how deep the queue was, so a partial read reports
        itself as partial."""
        ...

    async def apply_policy(self, policy: BrokerPolicyInterface) -> PolicyOutcome:
        """Write the policy, then read it back. `verified` is the read-back, never the
        write's status code (12.e)."""
        ...
