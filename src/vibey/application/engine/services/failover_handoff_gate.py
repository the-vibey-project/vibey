# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The no-loss gate's inputs for an engine failover or handback (ADR-0070).

`EngineFailoverService` reads the project's whole ledger and gates a brief over it; what
it cannot build itself is the brief producer, the range reference and the budget snapshot
the gate checks that ledger against. They are built here from the same read, the way the
wind-down builds them (`wind_down.py`): the deterministic floor producer, a reference to
exactly the events read, and the budget the ledger's own `BudgetSpent` events sum to.

The service reads the ledger again before it gates, and another job's events may land in
between: rule R6 would then fail a range that was only stale, in every mode, and a person
would be asked about a race. `run` retries a bounded number of times, with materials read
again, only when the ledger has actually moved; a gate that fails over an unmoved ledger
is a real failure and is reported as parked.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from uuid import UUID

from vibey.application.engine.contracts.engine_failover_decision import EngineFailoverDecision
from vibey.application.engine.models.handoff_materials import HandoffMaterials
from vibey.application.engine.services.deterministic_brief_producer import (
    DeterministicBriefProducer,
)
from vibey.application.engine.services.interfaces.failover_handoff_gate_interface import (
    FailoverHandoffGateInterface,
)
from vibey.application.engine.services.interfaces.ledger_reader_interface import (
    LedgerReaderInterface,
)
from vibey.application.engine.services.wind_down_orchestrator import WindDownOrchestrator
from vibey.domain.engine.services.ledger_ref import LedgerRef


class FailoverHandoffGate(FailoverHandoffGateInterface):
    """Declared by `interfaces/failover_handoff_gate_interface.py`."""

    DEFAULT_OBJECTIVE = "See the accepted spec in .vibey/context/spec.md."

    DEFAULT_MAX_ATTEMPTS = 3

    def __init__(
        self,
        *,
        ledger: LedgerReaderInterface,
        objective: str = DEFAULT_OBJECTIVE,
        max_attempts: int = DEFAULT_MAX_ATTEMPTS,
    ) -> None:
        self._ledger = ledger
        self._objective = objective
        self._max_attempts = max_attempts

    async def materials(self, project_id: UUID) -> HandoffMaterials:
        events = await self._ledger.all_for_project(project_id)
        return HandoffMaterials(
            events=events,
            producer=DeterministicBriefProducer(events=events, objective=self._objective),
            ref=LedgerRef.covering(events, uri=f"ledger://project/{project_id}"),
            budget=WindDownOrchestrator.budget_from_events(events),
        )

    async def run(
        self,
        project_id: UUID,
        call: Callable[[HandoffMaterials], Awaitable[EngineFailoverDecision]],
    ) -> EngineFailoverDecision:
        materials = await self.materials(project_id)
        decision = await call(materials)
        for _ in range(self._max_attempts - 1):
            if decision.result != "parked":
                break
            fresh = await self.materials(project_id)
            if fresh.ref == materials.ref:
                break
            materials = fresh
            decision = await call(materials)
        return decision
