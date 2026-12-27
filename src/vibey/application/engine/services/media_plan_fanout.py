# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from uuid import UUID

from vibey.application.engine.contracts.enqueue_request import EnqueueRequest
from vibey.application.engine.services.interfaces.job_repository_interface import (
    JobRepositoryInterface,
)
from vibey.application.engine.services.interfaces.media_plan_fanout_interface import (
    MediaPlanFanoutInterface,
)
from vibey.application.engine.services.interfaces.project_store_interface import (
    ProjectStoreInterface,
)
from vibey.application.engine.services.media_handler import MediaHandler
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.services.media_config import MediaConfig
from vibey.domain.engine.services.visual_inventory import VisualInventory


class MediaPlanFanout(MediaPlanFanoutInterface):
    """After the plan is published, one prompt job per manifest entry; each queues its own
    generation (plan section 14.3: inventory, plan, prompt, generate, moderate, preview)."""

    def __init__(
        self, *, projects: ProjectStoreInterface, jobs: JobRepositoryInterface, revision: int = 1
    ) -> None:
        self._projects = projects
        self._jobs = jobs
        self._revision = revision

    async def enqueue(self, project_id: UUID, cycle: int, inventory: VisualInventory) -> int:
        project = await self._projects.get(project_id)
        if project is None or not MediaConfig.from_data(project.config).generate:
            return 0
        manifest = MediaHandler.media_manifest(inventory)
        for asset_id in manifest:
            await self._jobs.enqueue(
                EnqueueRequest(
                    project_id=project_id,
                    cycle=cycle,
                    phase=Phase.VISUAL_DESIGN,
                    kind=MediaHandler.PROMPT_KIND,
                    idempotency_key=MediaHandler.media_job_key(
                        project_id,
                        cycle,
                        MediaHandler.PROMPT_KIND,
                        revision=self._revision,
                        asset_id=asset_id,
                    ),
                    payload={"asset_id": asset_id, "revision": self._revision},
                    work_item_id=asset_id,
                )
            )
        return len(manifest)
