# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.domain.engine.models.media_artifact import MediaArtifact
    from vibey.domain.engine.models.media_asset_record import MediaAssetRecord


@runtime_checkable
class MediaAssetStoreInterface(Protocol):
    async def load(
        self, project_id: UUID, cycle: int, asset_id: str, revision: int
    ) -> MediaAssetRecord | None: ...

    async def save(self, project_id: UUID, cycle: int, record: MediaAssetRecord) -> None: ...

    async def latest(self, project_id: UUID, cycle: int, asset_id: str) -> MediaAssetRecord | None:
        """The asset's newest revision, or `None` before any exists."""
        ...

    async def write_artifact(
        self, project_id: UUID, cycle: int, revision: int, artifact: MediaArtifact
    ) -> str:
        """Write a revision's file under the visual context and return its path relative
        to the repository. A revision is immutable: the same bytes again are a no-op, and
        different bytes are refused."""
        ...
