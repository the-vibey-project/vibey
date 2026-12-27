# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from datetime import datetime
    from uuid import UUID


@runtime_checkable
class SeatBacklogInterface(Protocol):
    """When the loop first saw each request waiting on each seat (ADR-0046 §4)."""

    def forwarded(self, seat: str, run_id: UUID, at: datetime) -> None:
        """Note a forwarded request; the first time seen is kept."""
        ...

    def started(self, seat: str, run_id: UUID) -> None:
        """Forget a request that started."""
        ...

    def trim(self, seat: str, depth: int) -> None:
        """Forget the oldest entries beyond the queue's depth."""
        ...

    def oldest_wait_seconds(self, seat: str, now: datetime) -> float | None:
        """The age of the oldest waiting request, or None when there is none."""
        ...

    def pending(self, seat: str) -> int:
        """How many requests are noted as waiting."""
        ...
