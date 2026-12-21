# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Durable ``visual.inventory`` / ``visual.plan`` handlers.

Task 5.7/5.8 scaffolding: an inventory producer fills the screen/state matrix
from the accepted DESIGN spec, and the plan stage publishes it as a reviewable
artifact. Media generation, the design-system contract, and the review gate
(tasks 5.8's remaining artifacts, 5.9-5.13) are not built yet -- this only
covers the inventory itself, mirroring how design/spec.py started in M1
before anything consumed it.
"""

from vibey.application.engine.contracts.enqueue_request import EnqueueRequest
from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.models.failure import Failure
from vibey.application.engine.models.queue import Queue
from vibey.application.engine.models.success import Success
from vibey.application.engine.services.interfaces.design_ledger_interface import (
    DesignLedgerInterface,
)
from vibey.application.engine.services.interfaces.job_repository_interface import (
    JobRepositoryInterface,
)
from vibey.application.engine.services.interfaces.visual_inventory_handler_interface import (
    VisualInventoryHandlerInterface,
)
from vibey.application.engine.services.interfaces.visual_inventory_producer_interface import (
    VisualInventoryProducerInterface,
)
from vibey.application.engine.services.interfaces.visual_inventory_repository_interface import (
    VisualInventoryRepositoryInterface,
)
from vibey.domain.engine.models.effort import Effort
from vibey.domain.engine.models.failure_class import FailureClass
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.services.job import Job


class VisualInventoryHandler(VisualInventoryHandlerInterface):
    def __init__(
        self,
        *,
        ledger: DesignLedgerInterface,
        producer: VisualInventoryProducerInterface,
        inventories: VisualInventoryRepositoryInterface,
        jobs: JobRepositoryInterface,
    ) -> None:
        self._ledger = ledger
        self._producer = producer
        self._inventories = inventories
        self._jobs = jobs

    async def handle(self, job: JobRecord) -> Queue.Outcome:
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
                idempotency_key=Job.idempotency_key(
                    job.project_id, job.cycle, "visual.plan", "plan"
                ),
                requirement={"effort": Effort.HIGH.name.lower()},
            )
        )
        return Success({"surfaces": len(inventory.surfaces)})
