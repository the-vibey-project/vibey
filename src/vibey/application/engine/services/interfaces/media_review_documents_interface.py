# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `MediaReviewDocuments` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.media_asset_record import MediaAssetRecord
    from vibey.domain.engine.models.media_manifest_entry import MediaManifestEntry
    from vibey.domain.engine.services.interfaces.asset_status_interface import AssetStatusInterface


@runtime_checkable
class MediaReviewDocumentsInterface(Protocol):
    @staticmethod
    def asset_preview(entry: MediaManifestEntry, record: MediaAssetRecord) -> str: ...

    @staticmethod
    def gallery(
        statuses: Sequence[AssetStatusInterface], manifest: Mapping[str, MediaManifestEntry]
    ) -> str: ...

    @staticmethod
    def decisions(statuses: Sequence[AssetStatusInterface]) -> str: ...
