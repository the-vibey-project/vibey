# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `AsyncOutbox` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import timedelta
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.bootstrap.contracts.outbox_message import OutboxMessage


@runtime_checkable
class AsyncOutboxInterface(Protocol):
    async def enqueue(self, idempotency_key: str, payload: Mapping[str, object]) -> bool:
        """Record a message once per key. True when this call inserted it."""
        ...

    async def claim_batch(self, limit: int, *, max_attempts: int = ...) -> list[OutboxMessage]:
        """Take up to `limit` pending messages, oldest first, skipping those another holds."""
        ...

    async def mark_sent(self, msg_id: str) -> None: ...

    async def mark_failed(self, msg_id: str, error: str, *, max_attempts: int = ...) -> None:
        """Count the attempt: back to pending, or failed once `max_attempts` is reached."""
        ...

    async def reclaim_stale(self, older_than: timedelta) -> int:
        """Return claims older than `older_than` to pending; how many were returned."""
        ...
