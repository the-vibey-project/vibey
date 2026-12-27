# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The engine failover's three working seams (ADR-0070): the reaction to a capacity
rejection, the restriction an active failover puts on selection, and the claim-time look
that probes and hands back.

Mirror `engine_failover_coordinator.py`, `engine_failover_guard.py` and
`engine_failover_prober.py` (ADR-0016). Interfaces declare; they never consume.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.contracts.engine_failover_reaction import EngineFailoverReaction
    from vibey.application.engine.contracts.job_record import JobRecord
    from vibey.domain.engine.models.engine_capacity import EngineCapacity
    from vibey.domain.engine.models.engine_id import EngineId


@runtime_checkable
class EngineFailoverCoordinatorInterface(Protocol):
    async def on_capacity_rejection(
        self, job: JobRecord, *, engine_id: EngineId, capacity: EngineCapacity.CapacityState
    ) -> EngineFailoverReaction:
        """What a capacity rejection from `engine_id` on `job` leads to. Records a failover
        only when one is configured, the engine can be probed and the target is switched on;
        never raises for a rejection that is not a failover's business."""
        ...
