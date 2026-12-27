# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import Protocol, runtime_checkable
from uuid import UUID


@runtime_checkable
class MultiProjectWorkerInterface(Protocol):
    """Serves every project with claimable work through each project's own loops (#1189)."""

    @property
    def last_served(self) -> UUID | None:
        """The project whose job this worker last ran, or None before the first."""
        ...

    async def run_once(self, slot: int = ...) -> bool:
        """Run at most one job, from the first project in claim order whose own loop
        claims one. `slot` picks which of that project's loops runs it, so parallel drive
        loops never share one. False when no project had anything this worker could claim.
        """
        ...
