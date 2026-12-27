# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""One ledger event for each change a lane makes to its read capacity (7.c)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.surface_name import SurfaceName


@runtime_checkable
class LaneCapacityRecorderInterface(Protocol):
    async def record(
        self,
        surface: SurfaceName,
        *,
        before: int,
        after: int,
        p95_seconds: float | None,
        samples: int,
    ) -> None:
        """Append one `LaneCapacityChanged` to the fleet ledger."""
        ...
