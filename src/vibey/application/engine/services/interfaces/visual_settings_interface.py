# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `VisualSettings` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.application.engine.models.failure import Failure
    from vibey.domain.engine.models.visual_config import VisualConfig
    from vibey.domain.engine.services.interfaces.media_config_interface import MediaConfigInterface


@runtime_checkable
class VisualSettingsInterface(Protocol):
    async def read(
        self, project_id: UUID
    ) -> tuple[MediaConfigInterface, VisualConfig] | Failure: ...
