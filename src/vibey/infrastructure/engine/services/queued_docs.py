# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Documentation, through its surface lane.

Each method is one call on the surface's lane. The lane's errors propagate unchanged, so a
caller handles them as it handles the direct adapter's; it never falls back to the backend.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from vibey.domain.engine.models.surface_name import SurfaceName
from vibey.infrastructure.engine.services.interfaces.queued_docs_interface import (
    QueuedDocsInterface,
)
from vibey.infrastructure.engine.services.surface_text_answer import SurfaceTextAnswer

if TYPE_CHECKING:
    from vibey.infrastructure.engine.services.interfaces.surface_lane_client_interface import (
        SurfaceLaneClientInterface,
    )


class QueuedDocs(QueuedDocsInterface):
    def __init__(self, client: SurfaceLaneClientInterface) -> None:
        self._client = client

    async def create_page(
        self, title: str, content: str, *, idempotency_key: str | None = None
    ) -> str:
        result = await self._client.call(
            SurfaceName.DOCS,
            "create_page",
            {"title": title, "content": content},
            idempotency_key=idempotency_key,
        )
        return SurfaceTextAnswer().of(SurfaceName.DOCS, "create_page", result)

    async def update_page(self, page_id: str, content: str) -> None:
        await self._client.call(
            SurfaceName.DOCS, "update_page", {"page_id": page_id, "content": content}
        )
