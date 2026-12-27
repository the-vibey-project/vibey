# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""In memory by design: after a restart, age counts from the restart (ADR-0046 §4)."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from vibey.infrastructure.engine.services.interfaces.seat_backlog_interface import (
    SeatBacklogInterface,
)


class SeatBacklog(SeatBacklogInterface):
    """First-seen times per seat, oldest first."""

    def __init__(self) -> None:
        self._seen: dict[str, dict[UUID, datetime]] = {}

    def forwarded(self, seat: str, run_id: UUID, at: datetime) -> None:
        # setdefault: a redelivered forward keeps the first time the loop saw it.
        self._seen.setdefault(seat, {}).setdefault(run_id, at)

    def started(self, seat: str, run_id: UUID) -> None:
        self._seen.get(seat, {}).pop(run_id, None)

    def trim(self, seat: str, depth: int) -> None:
        # A seat host in another process cannot report its starts, so the queue's own
        # count bounds the entries: the ones taken off its FIFO have started.
        waiting = self._seen.get(seat, {})
        for run_id in list(waiting)[: max(0, len(waiting) - depth)]:
            del waiting[run_id]

    def oldest_wait_seconds(self, seat: str, now: datetime) -> float | None:
        waiting = self._seen.get(seat, {})
        if not waiting:
            return None
        return max(0.0, (now - min(waiting.values())).total_seconds())

    def pending(self, seat: str) -> int:
        return len(self._seen.get(seat, {}))
