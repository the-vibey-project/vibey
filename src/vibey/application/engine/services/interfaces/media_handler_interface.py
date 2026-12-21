# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `MediaHandler` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.domain.engine.models.media_manifest_entry import MediaManifestEntry
    from vibey.domain.engine.services.interfaces.visual_inventory_interface import (
        VisualInventoryInterface,
    )


@runtime_checkable
class MediaHandlerInterface(Protocol):
    @staticmethod
    def media_job_key(
        project_id: UUID, cycle: int, kind: str, *, revision: int, asset_id: str
    ) -> str:
        """The queue's identity for one asset revision's job. The provider is chosen inside the job and pinned in the asset record, so the provider-scoped part of section 14.3's identity lives there (`MediaGenerationRequest.provider_key`)."""
        ...

    @staticmethod
    def media_manifest(inventory: VisualInventoryInterface) -> dict[str, MediaManifestEntry]: ...
