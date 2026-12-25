# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The issue tracker, through its surface lane.

Each method is one call on the surface's lane. The lane's errors propagate unchanged, so a
caller handles them as it handles the direct adapter's; it never falls back to the backend.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from vibey.domain.engine.models.surface_name import SurfaceName
from vibey.infrastructure.engine.services.interfaces.queued_tracker_interface import (
    QueuedTrackerInterface,
)
from vibey.infrastructure.engine.services.surface_text_answer import SurfaceTextAnswer

if TYPE_CHECKING:
    from vibey.infrastructure.engine.services.interfaces.surface_lane_client_interface import (
        SurfaceLaneClientInterface,
    )


class QueuedTracker(QueuedTrackerInterface):
    def __init__(self, client: SurfaceLaneClientInterface) -> None:
        self._client = client

    async def create_ticket(
        self, title: str, description: str, *, idempotency_key: str | None = None
    ) -> str:
        result = await self._client.call(
            SurfaceName.TRACKER,
            "create_ticket",
            {"title": title, "description": description},
            idempotency_key=idempotency_key,
        )
        return SurfaceTextAnswer().of(SurfaceName.TRACKER, "create_ticket", result)

    async def get_ticket_status(self, ticket_id: str) -> str:
        result = await self._client.call(
            SurfaceName.TRACKER, "get_ticket_status", {"ticket_id": ticket_id}
        )
        return SurfaceTextAnswer().of(SurfaceName.TRACKER, "get_ticket_status", result)
