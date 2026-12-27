# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The `EngineSelected` ledger event, written the same way in either invocation mode."""

from collections.abc import Sequence

from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.models.selection_inputs import SelectionInputs
from vibey.application.engine.services.interfaces.engine_selection_recorder_interface import (
    EngineSelectionRecorderInterface,
)
from vibey.application.engine.services.interfaces.phase_ledger_interface import (
    PhaseLedgerInterface,
)
from vibey.domain.engine.models.candidate import Candidate
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.event_kind import EventKind


class EngineSelectionRecorder(EngineSelectionRecorderInterface):
    """Ledger the decision as ``EngineSelected`` (7.c).

    ``candidates`` are the round the winner was chosen from. A job held for a local slot, or
    one that lost the race for the day's last overflow, selected nothing and records nothing.
    A replay after a crash writes a second event for the same job and ``attempt``. No capacity
    field ever enters the payload.
    """

    def __init__(self, *, ledger: PhaseLedgerInterface, pool: frozenset[EngineId]) -> None:
        self._ledger = ledger
        self._pool = pool

    async def record(
        self,
        job: JobRecord,
        inputs: SelectionInputs,
        winner: EngineId | None,
        candidates: Sequence[Candidate],
        *,
        outcome: str,
        detail: str | None,
    ) -> None:
        requirement = inputs.requirement
        await self._ledger.append_event(
            job.project_id,
            job.cycle,
            job.id,
            EventKind.ENGINE_SELECTED,
            {
                "outcome": outcome,
                "winner": None if winner is None else winner.value,
                "attempt": job.attempts,
                "effort": requirement.effort.name,
                "excluded": sorted(e.value for e in requirement.excluded),
                "affinity": None if inputs.affinity is None else inputs.affinity.value,
                "independence_waived": inputs.independence_waived,
                "pool": sorted(e.value for e in self._pool),
                "candidates": [
                    {
                        "engine_id": c.engine_id.value,
                        "tier": c.tier.value,
                        "base_weight": c.base_weight,
                        "health_factor": c.health_factor,
                        "fidelity_factor": c.fidelity_factor,
                        "cost_factor": c.cost_factor,
                        "affinity_factor": c.affinity_factor,
                        "effective_weight": c.effective_weight,
                        "current": c.current,
                        "order": c.order,
                    }
                    for c in candidates
                ],
                "detail": detail,
            },
        )
