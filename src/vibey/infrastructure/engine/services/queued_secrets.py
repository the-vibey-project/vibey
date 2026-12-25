# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Secrets, through its surface lane.

Each method is one call on the surface's lane. The lane's errors propagate unchanged, so a
caller handles them as it handles the direct adapter's; it never falls back to the backend.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from vibey.domain.engine.models.surface_name import SurfaceName
from vibey.infrastructure.engine.services.interfaces.queued_secrets_interface import (
    QueuedSecretsInterface,
)
from vibey.infrastructure.engine.services.surface_text_answer import SurfaceTextAnswer

if TYPE_CHECKING:
    from vibey.infrastructure.engine.services.interfaces.surface_lane_client_interface import (
        SurfaceLaneClientInterface,
    )


class QueuedSecrets(QueuedSecretsInterface):
    def __init__(self, client: SurfaceLaneClientInterface) -> None:
        self._client = client

    async def get_secret(self, key: str) -> str:
        result = await self._client.call(SurfaceName.SECRETS, "get_secret", {"key": key})
        return SurfaceTextAnswer().of(SurfaceName.SECRETS, "get_secret", result)

    async def set_secret(self, key: str, value: str) -> None:
        await self._client.call(SurfaceName.SECRETS, "set_secret", {"key": key, "value": value})
