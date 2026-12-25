# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A person's grant of a parked surface operation."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from uuid import UUID

    from vibey.infrastructure.engine.models.requeue_result import RequeueResult


@runtime_checkable
class SurfaceRequeuerInterface(Protocol):
    async def requeue(self, dead_letter_id: UUID, *, answered_by: str) -> RequeueResult:
        """Republish the retained request as a grant and mark the row answered, once."""
        ...
