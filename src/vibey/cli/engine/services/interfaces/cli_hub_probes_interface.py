# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `CliHubProbes` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.application.engine.models.hub_service_interface_support import HubDocument


@runtime_checkable
class CliHubProbesInterface(Protocol):
    async def status(self, project_id: UUID) -> HubDocument: ...

    def loops(self) -> HubDocument: ...

    def lanes(self) -> HubDocument: ...

    def lane_tail(self, events_path: str, after: int) -> HubDocument: ...

    async def doctor(self) -> HubDocument: ...

    async def ready(self) -> bool:
        """True when the database answers a read."""
        ...
