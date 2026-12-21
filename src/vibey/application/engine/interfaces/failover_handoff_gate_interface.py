# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The no-loss gate's inputs for an engine failover or handback (ADR-0070).

Mirrors `vibey/application/failover_handoff_gate.py` (ADR-0016). Interfaces declare; they
never consume. `HandoffMaterials` is the declared shape of what the gate is given, so it
lives here and the implementation imports it, not the other way round.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Protocol, runtime_checkable
from uuid import UUID

from vibey.application.engine.dto import EngineFailoverDecision
from vibey.application.engine.interfaces.ledger import BriefProducer
from vibey.domain.engine.handoff import BudgetSnapshot, LedgerRef
from vibey.domain.engine.ledger import LedgerEvent


@dataclass(frozen=True, slots=True)
class HandoffMaterials:
    events: tuple[LedgerEvent, ...]
    producer: BriefProducer
    ref: LedgerRef
    budget: BudgetSnapshot


@runtime_checkable
class FailoverHandoffGateInterface(Protocol):
    async def materials(self, project_id: UUID) -> HandoffMaterials:
        """The project's whole ledger as it stands, a brief producer over it, the range
        reference and the budget snapshot the no-loss gate checks them against."""
        ...

    async def run(
        self,
        project_id: UUID,
        call: Callable[[HandoffMaterials], Awaitable[EngineFailoverDecision]],
    ) -> EngineFailoverDecision:
        """`call` with fresh materials; a `parked` decision reached while the ledger was
        still moving (a gate checks a range that was already stale) is retried a bounded
        number of times with materials read again, so a race is never reported as a gate
        that needs a person."""
        ...
