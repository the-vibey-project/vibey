# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The loop cursor store seam. Interfaces declare; they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from collections.abc import Sequence
    from uuid import UUID

    from vibey.domain.engine.models.seat_cursor import SeatCursor


@runtime_checkable
class LoopCursorStoreInterface(Protocol):
    """A loop's round-robin cursors, per project (ADR-0046 §2)."""

    def load(self, project_id: UUID | None) -> tuple[SeatCursor, ...]:
        """The stored cursors, or none when there are no readable ones."""
        ...

    def save(self, project_id: UUID | None, cursors: Sequence[SeatCursor]) -> None:
        """Replace the stored cursors whole."""
        ...
