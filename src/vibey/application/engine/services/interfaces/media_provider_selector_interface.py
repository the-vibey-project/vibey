# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `MediaProviderSelector` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.application.engine.models.media_choice import MediaChoice
    from vibey.application.engine.services.interfaces.media_provider_interface import (
        MediaProviderInterface,
    )
    from vibey.domain.engine.models.media_requirement import MediaRequirement


@runtime_checkable
class MediaProviderSelectorInterface(Protocol):
    async def choose(
        self,
        project_id: UUID,
        cycle: int,
        *,
        requirement: MediaRequirement,
        providers: Sequence[MediaProviderInterface],
        config: Any,
    ) -> MediaChoice: ...
