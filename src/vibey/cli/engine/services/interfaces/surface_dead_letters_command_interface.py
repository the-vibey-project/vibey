# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `SurfaceDeadLettersCommand` offers; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class SurfaceDeadLettersCommandInterface(Protocol):
    """Lists the operations the surface lanes parked."""

    async def run(
        self, *, surface: str | None, include_answered: bool, limit: int, as_json: bool
    ) -> None:
        """Print them, newest first. A bad surface name is a usage error before any I/O."""
        ...
