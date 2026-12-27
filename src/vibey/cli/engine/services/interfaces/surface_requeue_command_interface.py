# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `SurfaceRequeueCommand` offers; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from uuid import UUID


@runtime_checkable
class SurfaceRequeueCommandInterface(Protocol):
    """A person's grant of one parked surface operation."""

    async def run(self, dead_letter_id: UUID, *, answered_by: str | None) -> int:
        """Grant it: 0 when the grant was published, 1 when it was refused."""
        ...
