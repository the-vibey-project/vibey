# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Object storage, through its surface lane.

Each method is one call on the surface's lane. The lane's errors propagate unchanged, so a
caller handles them as it handles the direct adapter's; it never falls back to the backend.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from vibey.domain.engine.models.surface_name import SurfaceName
from vibey.infrastructure.engine.services.interfaces.queued_blob_interface import (
    QueuedBlobInterface,
)
from vibey.infrastructure.engine.services.surface_bytes_answer import SurfaceBytesAnswer
from vibey.infrastructure.engine.services.surface_text_answer import SurfaceTextAnswer

if TYPE_CHECKING:
    from vibey.infrastructure.engine.services.interfaces.surface_lane_client_interface import (
        SurfaceLaneClientInterface,
    )


class QueuedBlob(QueuedBlobInterface):
    def __init__(self, client: SurfaceLaneClientInterface) -> None:
        self._client = client

    async def put_blob(
        self, bucket: str, key: str, content: bytes, content_type: str | None = None
    ) -> str:
        arguments = {
            "bucket": bucket,
            "key": key,
            "content": content,
            "content_type": content_type,
        }
        result = await self._client.call(SurfaceName.BLOB, "put_blob", arguments)
        return SurfaceTextAnswer().of(SurfaceName.BLOB, "put_blob", result)

    async def get_blob(self, bucket: str, key: str) -> bytes:
        result = await self._client.call(
            SurfaceName.BLOB, "get_blob", {"bucket": bucket, "key": key}
        )
        return SurfaceBytesAnswer().of(SurfaceName.BLOB, "get_blob", result)
