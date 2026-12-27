# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.models.failure import Failure
from vibey.application.engine.models.queue import Queue
from vibey.application.engine.models.success import Success
from vibey.application.engine.services._enqueuer import _Enqueuer
from vibey.application.engine.services.interfaces.job_repository_interface import (
    JobRepositoryInterface,
)
from vibey.application.engine.services.interfaces.media_prompt_handler_interface import (
    MediaPromptHandlerInterface,
)
from vibey.application.engine.services.interfaces.media_prompt_store_interface import (
    MediaPromptStoreInterface,
)
from vibey.application.engine.services.interfaces.media_review_store_interface import (
    MediaReviewStoreInterface,
)
from vibey.application.engine.services.interfaces.visual_inventory_repository_interface import (
    VisualInventoryRepositoryInterface,
)
from vibey.application.engine.services.media_handler import MediaHandler
from vibey.application.engine.services.media_review_handler import MediaReviewHandler
from vibey.application.engine.services.visual_settings import VisualSettings
from vibey.domain.engine.models.failure_class import FailureClass
from vibey.domain.engine.services.visual_review import VisualReview


class MediaPromptHandler(MediaPromptHandlerInterface):
    """`visual.media.prompt`: the prompt one revision is generated from -- the manifest's
    own for the first, and for a regeneration that prompt plus the feedback on every
    earlier revision. Recorded and published (`prompts/<asset-id>.md`), then generation is
    queued, so the prompt a provider was given is always on disk beside its output."""

    def __init__(
        self,
        *,
        settings: VisualSettings,
        inventories: VisualInventoryRepositoryInterface,
        prompts: MediaPromptStoreInterface,
        reviews: MediaReviewStoreInterface,
        jobs: JobRepositoryInterface,
    ) -> None:
        self._settings = settings
        self._inventories = inventories
        self._prompts = prompts
        self._reviews = reviews
        self._queue = _Enqueuer(jobs)

    async def handle(self, job: JobRecord) -> Queue.Outcome:
        if job.kind != MediaHandler.PROMPT_KIND:
            return Failure(FailureClass.VIBEY, f"expected {MediaHandler.PROMPT_KIND} job")
        parsed = MediaReviewHandler._asset_payload(job)
        if parsed is None:
            return Failure(FailureClass.VIBEY, "media job payload needs asset_id and revision")
        asset_id, revision = parsed
        configs = await self._settings.read(job.project_id)
        if isinstance(configs, Failure):
            return configs
        media, visual = configs
        if not media.generate:
            return Success({"asset_id": asset_id, "skipped": "media generation is off"})
        inventory = await self._inventories.load(job.project_id, job.cycle)
        entry = None if inventory is None else MediaHandler.media_manifest(inventory).get(asset_id)
        if entry is None:
            return Failure(FailureClass.WORK, f"no media manifest entry for {asset_id!r}")
        feedback = []
        for earlier in range(1, revision):
            decision = await self._reviews.load_decision(
                job.project_id, job.cycle, asset_id, earlier
            )
            if decision is not None and decision.feedback:
                feedback.append(decision.feedback)
        prompt = VisualReview.revised_prompt(
            entry.prompt, feedback, max_chars=visual.max_feedback_chars
        )
        try:
            path = await self._prompts.save(job.project_id, job.cycle, asset_id, revision, prompt)
        except ValueError as error:
            return Failure(FailureClass.VIBEY, str(error))
        await self._queue.enqueue(
            job, MediaHandler.GENERATE_KIND, revision=revision, asset_id=asset_id
        )
        return Success({"asset_id": asset_id, "revision": revision, "prompt": path})
