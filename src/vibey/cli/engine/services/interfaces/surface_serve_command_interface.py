# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `SurfaceServeCommand` offers; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    import asyncio

    from vibey.domain.engine.models.surface_name import SurfaceName


@runtime_checkable
class SurfaceServeCommandInterface(Protocol):
    """Runs one surface's lane, or every surface's, until stopped."""

    def names(self, name: str | None, all_: bool) -> tuple[SurfaceName, ...]:
        """The surfaces asked for: exactly one of a name and `--all`."""
        ...

    async def run(self, names: tuple[SurfaceName, ...], stop: asyncio.Event) -> int:
        """Serve until ``stop``, SIGTERM or SIGINT; the highest of the lanes' exit codes."""
        ...
