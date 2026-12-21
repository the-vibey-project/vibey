# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from vibey.application.engine.contracts.enqueue_request import EnqueueRequest
from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.models.failure import Failure
from vibey.application.engine.models.queue import Queue
from vibey.application.engine.models.success import Success
from vibey.application.engine.services.interfaces.job_repository_interface import (
    JobRepositoryInterface,
)
from vibey.application.engine.services.interfaces.media_asset_store_interface import (
    MediaAssetStoreInterface,
)
from vibey.application.engine.services.interfaces.media_preview_handler_interface import (
    MediaPreviewHandlerInterface,
)
from vibey.application.engine.services.interfaces.media_review_store_interface import (
    MediaReviewStoreInterface,
)
from vibey.application.engine.services.interfaces.visual_inventory_repository_interface import (
    VisualInventoryRepositoryInterface,
)
from vibey.application.engine.services.media_handler import MediaHandler
from vibey.application.engine.services.media_review_documents import MediaReviewDocuments
from vibey.application.engine.services.media_review_handler import MediaReviewHandler
from vibey.application.engine.services.media_review_state import MediaReviewState
from vibey.application.engine.services.visual_settings import VisualSettings
from vibey.domain.engine.models.failure_class import FailureClass
from vibey.domain.engine.models.phase import Phase


class MediaPreviewHandler(MediaPreviewHandlerInterface):
    """`visual.media.preview`: the preview of one settled revision and, once every asset
    has settled, the gallery and the review job. Whichever asset settles last queues the
    review; the others see an unsettled neighbour and leave it to that one."""

    def __init__(
        self,
        *,
        settings: VisualSettings,
        inventories: VisualInventoryRepositoryInterface,
        assets: MediaAssetStoreInterface,
        reviews: MediaReviewStoreInterface,
        state: MediaReviewState,
        jobs: JobRepositoryInterface,
    ) -> None:
        self._settings = settings
        self._inventories = inventories
        self._assets = assets
        self._reviews = reviews
        self._state = state
        self._jobs = jobs
        self._docs = MediaReviewDocuments()

    async def handle(self, job: JobRecord) -> Queue.Outcome:
        if job.kind != MediaHandler.PREVIEW_KIND:
            return Failure(FailureClass.VIBEY, f"expected {MediaHandler.PREVIEW_KIND} job")
        parsed = MediaReviewHandler._asset_payload(job)
        if parsed is None:
            return Failure(FailureClass.VIBEY, "media job payload needs asset_id and revision")
        asset_id, revision = parsed
        configs = await self._settings.read(job.project_id)
        if isinstance(configs, Failure):
            return configs
        if not configs[0].generate:
            return Success({"asset_id": asset_id, "skipped": "media generation is off"})
        inventory = await self._inventories.load(job.project_id, job.cycle)
        manifest = {} if inventory is None else MediaHandler.media_manifest(inventory)
        entry = manifest.get(asset_id)
        record = await self._assets.load(job.project_id, job.cycle, asset_id, revision)
        if entry is None or record is None:
            return Failure(FailureClass.WORK, f"nothing to preview for {asset_id!r} r{revision}")
        path = await self._reviews.write_preview(
            job.project_id, job.cycle, asset_id, self._docs.asset_preview(entry, record)
        )
        statuses = await self._state.newest(job.project_id, job.cycle, tuple(manifest))
        if not all(status.settled for status in statuses):
            return Success({"asset_id": asset_id, "preview": path, "review": "waiting"})
        await self._reviews.write_preview(
            job.project_id, job.cycle, "index", self._docs.gallery(statuses, manifest)
        )
        revisions = {status.asset_id: status.revision for status in statuses}
        await self._jobs.enqueue(
            EnqueueRequest(
                project_id=job.project_id,
                cycle=job.cycle,
                phase=Phase.VISUAL_DESIGN,
                kind=MediaHandler.REVIEW_KIND,
                idempotency_key=MediaHandler.media_job_key(
                    job.project_id,
                    job.cycle,
                    MediaHandler.REVIEW_KIND,
                    revision=sum(revisions.values()),
                    asset_id=MediaReviewHandler.GALLERY,
                ),
                payload={"revisions": revisions},
                work_item_id=MediaReviewHandler.GALLERY,
            )
        )
        return Success({"asset_id": asset_id, "preview": path, "review": "queued"})
