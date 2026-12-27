# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import Protocol, runtime_checkable
from uuid import UUID

type HubDocument = object


@runtime_checkable
class HubProbesInterface(Protocol):
    """The reads that are composed outside the application layer: a project's status,
    the loops, the lanes on this computer, and the hub's own health checks."""

    async def status(self, project_id: UUID) -> HubDocument:
        """`vibey status --json` for one project."""
        ...

    def loops(self) -> HubDocument:
        """`vibey loops --json`."""
        ...

    def lanes(self) -> HubDocument:
        """Every lane running on this computer, as a client lists them."""
        ...

    async def doctor(self) -> HubDocument:
        """The checks the hub runs itself; `vibey doctor` on the host is the full check."""
        ...

    def lane_tail(self, events_path: str, after: int) -> HubDocument:
        """A listed lane's complete lines after byte `after`, and the offset to resume
        from. Raises `UnknownLane` for a path that is not a listed lane."""
        ...
