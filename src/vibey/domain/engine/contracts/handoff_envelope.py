# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.gate_result import GateResult
from vibey.domain.engine.models.handoff_brief import HandoffBrief
from vibey.domain.engine.models.handoff_reason import HandoffReason
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.repo_state import RepoState
from vibey.domain.engine.services.budget_ledger import BudgetLedger as BudgetSnapshot
from vibey.domain.engine.services.ledger_ref import LedgerRef


@dataclass(frozen=True, slots=True)
class HandoffEnvelope:
    schema_version: int
    handoff_id: UUID
    project_id: UUID
    cycle: int
    phase: Phase
    from_engine: EngineId | None
    to_engine: EngineId
    reason: HandoffReason
    produced_at: datetime
    brief: HandoffBrief
    repo_state: RepoState
    ledger_ref: LedgerRef
    budget: BudgetSnapshot
    gate: GateResult
