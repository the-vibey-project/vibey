# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `LoopSubmitCommand` offers; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from pathlib import Path


@runtime_checkable
class LoopSubmitCommandInterface(Protocol):
    """Sends one pinned run through its loop."""

    async def run(
        self,
        *,
        engine: str,
        prompt_file: Path,
        cwd: Path,
        model: str | None,
        timeout_seconds: int,
    ) -> int:
        """Report how it ended: the run's own exit code, 75 when saturated, 69 when
        unroutable, 2 on bad usage and 1 otherwise."""
        ...
