# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Files, through its surface lane.

Each method is one call on the surface's lane. The lane's errors propagate unchanged, so a
caller handles them as it handles the direct adapter's; it never falls back to the backend.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from vibey.domain.engine.models.surface_name import SurfaceName
from vibey.infrastructure.engine.services.interfaces.queued_files_interface import (
    QueuedFilesInterface,
)
from vibey.infrastructure.engine.services.surface_bytes_answer import SurfaceBytesAnswer
from vibey.infrastructure.engine.services.surface_text_answer import SurfaceTextAnswer

if TYPE_CHECKING:
    from vibey.infrastructure.engine.services.interfaces.surface_lane_client_interface import (
        SurfaceLaneClientInterface,
    )


class QueuedFiles(QueuedFilesInterface):
    def __init__(self, client: SurfaceLaneClientInterface) -> None:
        self._client = client

    async def upload_file(self, remote_path: str, content: bytes) -> str:
        result = await self._client.call(
            SurfaceName.FILES, "upload_file", {"remote_path": remote_path, "content": content}
        )
        return SurfaceTextAnswer().of(SurfaceName.FILES, "upload_file", result)

    async def download_file(self, remote_path: str) -> bytes:
        result = await self._client.call(
            SurfaceName.FILES, "download_file", {"remote_path": remote_path}
        )
        return SurfaceBytesAnswer().of(SurfaceName.FILES, "download_file", result)
