# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from datetime import timedelta
from uuid import UUID

from vibey.application.engine.contracts.enqueue_request import EnqueueRequest
from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.models.defer import Defer
from vibey.application.engine.models.failure import Failure
from vibey.application.engine.services.interfaces.clock_interface import ClockInterface
from vibey.application.engine.services.interfaces.job_repository_interface import (
    JobRepositoryInterface,
)
from vibey.application.engine.services.interfaces.media_asset_store_interface import (
    MediaAssetStoreInterface,
)
from vibey.application.engine.services.interfaces.media_handler_base_interface import (
    MediaHandlerBaseInterface,
)
from vibey.application.engine.services.interfaces.media_provider_catalog_interface import (
    MediaProviderCatalogInterface,
)
from vibey.application.engine.services.interfaces.project_store_interface import (
    ProjectStoreInterface,
)
from vibey.application.engine.services.media_handler import MediaHandler
from vibey.domain.engine.models.config_error import ConfigError
from vibey.domain.engine.models.failure_class import FailureClass
from vibey.domain.engine.models.media_asset_record import MediaAssetRecord
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.services.media_config import MediaConfig


class _MediaHandlerBase(MediaHandlerBaseInterface):
    def __init__(
        self,
        *,
        projects: ProjectStoreInterface,
        assets: MediaAssetStoreInterface,
        catalog: MediaProviderCatalogInterface,
        jobs: JobRepositoryInterface,
        clock: ClockInterface,
    ) -> None:
        self._projects = projects
        self._assets = assets
        self._catalog = catalog
        self._jobs = jobs
        self._clock = clock

    async def _config(self, project_id: UUID) -> MediaConfig | Failure:
        project = await self._projects.get(project_id)
        if project is None:
            return Failure(FailureClass.WORK, "unknown project")
        try:
            return MediaConfig.from_data(project.config)
        except ConfigError as error:
            return Failure(FailureClass.WORK, f"unusable [media] configuration: {error}")

    def _wait(self, config: MediaConfig, detail: str) -> Defer:
        return Defer(
            retry_at=self._clock.now() + timedelta(seconds=config.poll_seconds), detail=detail
        )

    async def _enqueue_preview(self, job: JobRecord, asset_id: str, revision: int) -> None:
        """Once per asset revision, however many times the poll that settled it runs."""
        await self._jobs.enqueue(
            EnqueueRequest(
                project_id=job.project_id,
                cycle=job.cycle,
                phase=Phase.VISUAL_DESIGN,
                kind=MediaHandler.PREVIEW_KIND,
                idempotency_key=MediaHandler.media_job_key(
                    job.project_id,
                    job.cycle,
                    MediaHandler.PREVIEW_KIND,
                    revision=revision,
                    asset_id=asset_id,
                ),
                payload={"asset_id": asset_id, "revision": revision},
                work_item_id=asset_id,
            )
        )

    async def _enqueue_poll(
        self, job: JobRecord, record: MediaAssetRecord, config: MediaConfig, *, wait: bool
    ) -> None:
        run_after = self._clock.now() + timedelta(seconds=config.poll_seconds) if wait else None
        await self._jobs.enqueue(
            EnqueueRequest(
                project_id=job.project_id,
                cycle=job.cycle,
                phase=Phase.VISUAL_DESIGN,
                kind=MediaHandler.POLL_KIND,
                idempotency_key=MediaHandler.media_job_key(
                    job.project_id,
                    job.cycle,
                    MediaHandler.POLL_KIND,
                    revision=record.revision,
                    asset_id=record.asset_id,
                ),
                payload={"asset_id": record.asset_id, "revision": record.revision},
                work_item_id=record.asset_id,
                run_after=run_after,
            )
        )
