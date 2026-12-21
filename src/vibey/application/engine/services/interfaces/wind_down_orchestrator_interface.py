# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `WindDownOrchestrator` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.contracts.job_record import JobRecord
    from vibey.application.engine.contracts.stop_summary import StopSummary
    from vibey.domain.engine.models.effort import Effort
    from vibey.domain.engine.models.engine_id import EngineId
    from vibey.domain.engine.models.ledger_event import LedgerEvent
    from vibey.domain.engine.services.interfaces.budget_ledger_interface import (
        BudgetLedgerInterface,
    )


@runtime_checkable
class WindDownOrchestratorInterface(Protocol):
    @staticmethod
    def budget_from_events(events: Sequence[LedgerEvent]) -> BudgetLedgerInterface:
        """R8 (budget carry) requires the envelope's snapshot to equal the ledger's own BUDGET_SPENT sums, so derive it from the same events the gate will check rather than trusting any separate counter."""
        ...

    async def execute(
        self,
        *,
        job: JobRecord,
        worktree_path: Path,
        engine_id: EngineId,
        effort: Effort,
        stop: StopSummary,
    ) -> Any: ...
