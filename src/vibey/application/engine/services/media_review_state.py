# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Mapping
from uuid import UUID

from vibey.application.engine.services.interfaces.media_asset_store_interface import (
    MediaAssetStoreInterface,
)
from vibey.application.engine.services.interfaces.media_review_state_interface import (
    MediaReviewStateInterface,
)
from vibey.application.engine.services.interfaces.media_review_store_interface import (
    MediaReviewStoreInterface,
)
from vibey.domain.engine.models.media_asset_record import MediaAssetRecord
from vibey.domain.engine.services.asset_status import AssetStatus


class MediaReviewState(MediaReviewStateInterface):
    """Each asset's revision and the decision on it, as one read."""

    def __init__(
        self, *, assets: MediaAssetStoreInterface, reviews: MediaReviewStoreInterface
    ) -> None:
        self._assets = assets
        self._reviews = reviews

    async def newest(
        self, project_id: UUID, cycle: int, asset_ids: tuple[str, ...]
    ) -> tuple[AssetStatus, ...]:
        statuses = []
        for asset_id in asset_ids:
            record = await self._assets.latest(project_id, cycle, asset_id)
            statuses.append(await self._status(project_id, cycle, asset_id, record))
        return tuple(statuses)

    async def pinned(
        self, project_id: UUID, cycle: int, revisions: Mapping[str, int]
    ) -> tuple[AssetStatus, ...]:
        statuses = []
        for asset_id, revision in revisions.items():
            record = await self._assets.load(project_id, cycle, asset_id, revision)
            statuses.append(await self._status(project_id, cycle, asset_id, record))
        return tuple(statuses)

    async def _status(
        self, project_id: UUID, cycle: int, asset_id: str, record: MediaAssetRecord | None
    ) -> AssetStatus:
        decision = (
            None
            if record is None
            else await self._reviews.load_decision(project_id, cycle, asset_id, record.revision)
        )
        return AssetStatus(asset_id, record, decision)
