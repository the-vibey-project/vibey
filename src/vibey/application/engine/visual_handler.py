# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Durable ``visual.inventory`` / ``visual.plan`` handlers.

Task 5.7/5.8 scaffolding: an inventory producer fills the screen/state matrix
from the accepted DESIGN spec, and the plan stage publishes it as a reviewable
artifact. Media generation, the design-system contract, and the review gate
(tasks 5.8's remaining artifacts, 5.9-5.13) are not built yet -- this only
covers the inventory itself, mirroring how design/spec.py started in M1
before anything consumed it.
"""

from vibey.application.engine.design_handler import DesignLedger
from vibey.application.engine.dto import EnqueueRequest, JobRecord
from vibey.application.engine.interfaces import (
    VisualInventoryProducer,
    VisualInventoryRepository,
)
from vibey.application.engine.media_handler import MediaPlanFanout
from vibey.application.engine.ports import JobRepository
from vibey.application.engine.worker import Failure, Outcome, Success
from vibey.domain.engine.effort import Effort
from vibey.domain.engine.job import FailureClass, idempotency_key
from vibey.domain.engine.phase import Phase


class VisualInventoryHandler:
    def __init__(
        self,
        *,
        ledger: DesignLedger,
        producer: VisualInventoryProducer,
        inventories: VisualInventoryRepository,
        jobs: JobRepository,
    ) -> None:
        self._ledger = ledger
        self._producer = producer
        self._inventories = inventories
        self._jobs = jobs

    async def handle(self, job: JobRecord) -> Outcome:
        if job.kind != "visual.inventory":
            return Failure(FailureClass.VIBEY, "expected visual.inventory job")
        events = await self._ledger.all_for_project(job.project_id)
        inventory = await self._producer.inventory(events)
        violations = inventory.is_complete()
        if violations:
            return Failure(FailureClass.WORK, "; ".join(violations))
        await self._inventories.save(job.project_id, job.cycle, inventory)
        await self._jobs.enqueue(
            EnqueueRequest(
                project_id=job.project_id,
                cycle=job.cycle,
                phase=Phase.VISUAL_DESIGN,
                kind="visual.plan",
                idempotency_key=idempotency_key(job.project_id, job.cycle, "visual.plan", "plan"),
                requirement={"effort": Effort.HIGH.name.lower()},
            )
        )
        return Success({"surfaces": len(inventory.surfaces)})


class VisualPlanHandler:
    def __init__(
        self,
        *,
        inventories: VisualInventoryRepository,
        media: MediaPlanFanout | None = None,
    ) -> None:
        """`media`, when given, queues one `visual.media.generate` job per manifest entry
        once the plan is published; without it the plan is only published."""
        self._inventories = inventories
        self._media = media

    async def handle(self, job: JobRecord) -> Outcome:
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


# Re-exported for the same reason `application/ports.py` re-exports the
# interfaces package: the seam moved, the import path should not break.
__all__ = [
    "VisualInventoryProducer",
    "VisualInventoryRepository",
]
