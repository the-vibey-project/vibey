# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Mapping

from vibey.application.engine.contracts.enqueue_request import EnqueueRequest
from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.services.interfaces.enqueuer_interface import EnqueuerInterface
from vibey.application.engine.services.interfaces.job_repository_interface import (
    JobRepositoryInterface,
)
from vibey.application.engine.services.media_handler import MediaHandler
from vibey.domain.engine.models.phase import Phase


class _Enqueuer(EnqueuerInterface):
    def __init__(self, jobs: JobRepositoryInterface) -> None:
        self._jobs = jobs

    async def enqueue(
        self,
        job: JobRecord,
        kind: str,
        *,
        revision: int,
        asset_id: str,
        payload: Mapping[str, object] | None = None,
    ) -> None:
        await self._jobs.enqueue(
            EnqueueRequest(
                project_id=job.project_id,
                cycle=job.cycle,
                phase=Phase.VISUAL_DESIGN,
                kind=kind,
                idempotency_key=MediaHandler.media_job_key(
                    job.project_id, job.cycle, kind, revision=revision, asset_id=asset_id
                ),
                payload=payload or {"asset_id": asset_id, "revision": revision},
                work_item_id=asset_id,
            )
        )
