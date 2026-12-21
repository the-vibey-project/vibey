# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The no-loss gate's inputs for an engine failover or handback (ADR-0070).

Mirrors `vibey/application/failover_handoff_gate.py` (ADR-0016). Interfaces declare; they
never consume. `HandoffMaterials` is the declared shape of what the gate is given, so it
lives here and the implementation imports it, not the other way round.
"""

from __future__ import annotations

from dataclasses import dataclass

from vibey.application.engine.services.interfaces.brief_producer_interface import (
    BriefProducerInterface,
)
from vibey.domain.engine.models.ledger_event import LedgerEvent
from vibey.domain.engine.services.budget_ledger import BudgetLedger as BudgetSnapshot
from vibey.domain.engine.services.ledger_ref import LedgerRef


@dataclass(frozen=True, slots=True)
class HandoffMaterials:
    events: tuple[LedgerEvent, ...]
    producer: BriefProducerInterface
    ref: LedgerRef
    budget: BudgetSnapshot
