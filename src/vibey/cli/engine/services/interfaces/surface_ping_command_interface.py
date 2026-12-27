# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `SurfacePingCommand` offers; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.surface_name import SurfaceName


@runtime_checkable
class SurfacePingCommandInterface(Protocol):
    """Asks each lane who it is."""

    async def run(self, names: tuple[SurfaceName, ...], *, as_json: bool) -> int:
        """Print every answer; 0 when all answered, else 1."""
        ...
