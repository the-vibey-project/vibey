# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.models.failure import Failure
from vibey.application.engine.models.queue import Queue
from vibey.application.engine.models.success import Success
from vibey.application.engine.services.interfaces.visual_inventory_repository_interface import (
    VisualInventoryRepositoryInterface,
)
from vibey.application.engine.services.interfaces.visual_plan_handler_interface import (
    VisualPlanHandlerInterface,
)
from vibey.application.engine.services.media_plan_fanout import MediaPlanFanout
from vibey.domain.engine.models.failure_class import FailureClass


class VisualPlanHandler(VisualPlanHandlerInterface):
    def __init__(
        self,
        *,
        inventories: VisualInventoryRepositoryInterface,
        media: MediaPlanFanout | None = None,
    ) -> None:
        """`media`, when given, queues one `visual.media.generate` job per manifest entry
        once the plan is published; without it the plan is only published."""
        self._inventories = inventories
        self._media = media

    async def handle(self, job: JobRecord) -> Queue.Outcome:
        if job.kind != "visual.plan":
            return Failure(FailureClass.VIBEY, "expected visual.plan job")
        inventory = await self._inventories.load(job.project_id, job.cycle)
        if inventory is None:
            return Failure(FailureClass.WORK, "no visual inventory exists")
        await self._inventories.publish(job.project_id, job.cycle, inventory)
        result: dict[str, object] = {"surfaces": len(inventory.surfaces)}
        if self._media is not None:
            result["media_assets"] = await self._media.enqueue(job.project_id, job.cycle, inventory)
        return Success(result)
