# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `PostgresSurfaceDeadLetterRepository` offers; interfaces declare, they never consume."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.infrastructure.engine.models.surface_dead_letter_entry import (
        SurfaceDeadLetterEntry,
    )
    from vibey.infrastructure.engine.models.surface_dead_letter_record import (
        SurfaceDeadLetterRecord,
    )


@runtime_checkable
class PostgresSurfaceDeadLetterRepositoryInterface(Protocol):
    async def record(self, entry: SurfaceDeadLetterEntry) -> bool:
        """Write the dead letter; False when that one was already recorded."""
        ...

    async def get(self, dead_letter_id: UUID) -> SurfaceDeadLetterRecord | None: ...

    async def recent(
        self, *, surface: str | None = None, include_answered: bool = False, limit: int = 100
    ) -> tuple[SurfaceDeadLetterRecord, ...]:
        """Newest first, the open ones only unless asked for more."""
        ...

    async def mark_answered(
        self,
        dead_letter_id: UUID,
        *,
        answered_by: str,
        requeue_request_id: str | None,
        at: datetime,
    ) -> bool:
        """Answer an open dead letter; True exactly once per row."""
        ...
