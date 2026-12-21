# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.models.failure import Failure
from vibey.application.engine.models.queue import Queue
from vibey.application.engine.models.success import Success
from vibey.application.engine.services._enqueuer import _Enqueuer
from vibey.application.engine.services.interfaces.job_repository_interface import (
    JobRepositoryInterface,
)
from vibey.application.engine.services.interfaces.media_asset_store_interface import (
    MediaAssetStoreInterface,
)
from vibey.application.engine.services.interfaces.media_regenerate_handler_interface import (
    MediaRegenerateHandlerInterface,
)
from vibey.application.engine.services.interfaces.media_review_store_interface import (
    MediaReviewStoreInterface,
)
from vibey.application.engine.services.media_handler import MediaHandler
from vibey.application.engine.services.media_review_handler import MediaReviewHandler
from vibey.application.engine.services.visual_settings import VisualSettings
from vibey.domain.engine.models.asset_decision import AssetDecision
from vibey.domain.engine.models.failure_class import FailureClass


class MediaRegenerateHandler(MediaRegenerateHandlerInterface):
    """`visual.media.regenerate`: open the next revision of an asset a person sent back.

    Checks the decision it acts on and the bound, then queues the new revision's prompt.
    The earlier revision, its file and its decision are left exactly as they were."""

    def __init__(
        self,
        *,
        settings: VisualSettings,
        assets: MediaAssetStoreInterface,
        reviews: MediaReviewStoreInterface,
        jobs: JobRepositoryInterface,
    ) -> None:
        self._settings = settings
        self._assets = assets
        self._reviews = reviews
        self._queue = _Enqueuer(jobs)

    async def handle(self, job: JobRecord) -> Queue.Outcome:
        if job.kind != MediaHandler.REGENERATE_KIND:
            return Failure(FailureClass.VIBEY, f"expected {MediaHandler.REGENERATE_KIND} job")
        parsed = MediaReviewHandler._asset_payload(job)
        if parsed is None:
            return Failure(FailureClass.VIBEY, "media job payload needs asset_id and revision")
        asset_id, revision = parsed
        configs = await self._settings.read(job.project_id)
        if isinstance(configs, Failure):
            return configs
        decision = await self._reviews.load_decision(job.project_id, job.cycle, asset_id, revision)
        if decision is None or decision.decision is not AssetDecision.REGENERATE:
            return Failure(
                FailureClass.WORK, f"no regeneration was requested for {asset_id!r} r{revision}"
            )
        if revision > configs[1].max_regenerations:
            return Failure(
                FailureClass.WORK,
                f"{asset_id!r} is at its limit of {configs[1].max_regenerations} regeneration(s)",
            )
        if await self._assets.load(job.project_id, job.cycle, asset_id, revision) is None:
            return Failure(FailureClass.WORK, f"{asset_id!r} r{revision} has no record")
        await self._queue.enqueue(
            job, MediaHandler.PROMPT_KIND, revision=revision + 1, asset_id=asset_id
        )
        return Success({"asset_id": asset_id, "revision": revision + 1})
