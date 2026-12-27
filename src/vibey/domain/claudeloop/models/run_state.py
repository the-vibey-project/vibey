# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from vibey.domain.claudeloop.models.phase import Phase
from vibey.domain.claudeloop.services.budget_ledger import BudgetLedger


@dataclass(frozen=True, slots=True)
class RunState:
    phase: Phase
    ledger: BudgetLedger
    started_waiting_at: datetime | None = None
    probe_count: int = 0
    failure_reason: str | None = None
