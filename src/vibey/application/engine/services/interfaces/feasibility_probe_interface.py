# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.application.engine.contracts.coordinate_reading import CoordinateReading


@runtime_checkable
class FeasibilityProbeInterface(Protocol):
    """Measures coordinates the engine sweep cannot see, for one project."""

    async def read(self, project_id: UUID) -> tuple[CoordinateReading, ...]:
        """Every coordinate this probe looked at, measured or unknown with its reason."""
        ...
