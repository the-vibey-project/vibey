# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Outbox` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.bootstrap.contracts.outbox_message import OutboxMessage


@runtime_checkable
class OutboxInterface(Protocol):
    def enqueue(self, *, idempotency_key: str, payload: dict[str, Any]) -> OutboxMessage: ...

    def claim(self, msg_id: str) -> bool: ...

    def mark_sent(self, msg_id: str) -> None: ...

    def mark_failed(self, msg_id: str, error: str, *, max_attempts: int = ...) -> None: ...

    @staticmethod
    def drain_outbox(
        session: Any,
        sender_fn: Callable[[dict[str, Any]], None],
        *,
        batch_size: int = ...,
        max_attempts: int = ...,
        table: str = ...,
    ) -> int:
        """Claim and drain pending outbox rows. Returns count sent."""
        ...
