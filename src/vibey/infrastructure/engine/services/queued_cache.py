# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The cache, through its surface lane.

Each method is one call on the surface's lane. The lane's errors propagate unchanged, so a
caller handles them as it handles the direct adapter's; it never falls back to the backend.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from vibey.domain.engine.models.surface_name import SurfaceName
from vibey.infrastructure.engine.services.interfaces.queued_cache_interface import (
    QueuedCacheInterface,
)
from vibey.infrastructure.engine.services.surface_text_answer import SurfaceTextAnswer

if TYPE_CHECKING:
    from vibey.infrastructure.engine.services.interfaces.surface_lane_client_interface import (
        SurfaceLaneClientInterface,
    )


class QueuedCache(QueuedCacheInterface):
    def __init__(self, client: SurfaceLaneClientInterface) -> None:
        self._client = client

    async def get(self, key: str) -> str | None:
        result = await self._client.call(SurfaceName.CACHE, "get", {"key": key})
        return SurfaceTextAnswer().optional(SurfaceName.CACHE, "get", result)

    async def set(self, key: str, value: str, ttl_seconds: int | None = None) -> None:
        await self._client.call(
            SurfaceName.CACHE, "set", {"key": key, "value": value, "ttl_seconds": ttl_seconds}
        )

    async def delete(self, key: str) -> None:
        await self._client.call(SurfaceName.CACHE, "delete", {"key": key})
