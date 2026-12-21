# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass
from uuid import UUID

from vibey.domain.engine.models.cap_history_entry import (
    CapHistoryEntry,
)
from vibey.domain.engine.services.budget_ledger import BudgetLedger


@dataclass(frozen=True, slots=True)
class ProjectBudget:
    """A project's caps, its current cycle's spend against them, and every change to
    the caps (`vibey budget`).

    `budget` is the brake's own reading, never a second opinion: the caps through
    `LedgerBudgetSource.caps_from_config`, the spend through `LedgerBudgetSource.current`
    -- what the worker checks before every BUILD session. `history` is read back from
    the ledger's `BudgetCapChanged` events, oldest first.
    """

    project_id: UUID
    name: str
    cycle: int
    budget: BudgetLedger
    history: tuple[CapHistoryEntry, ...] = ()

    @property
    def exhausted(self) -> bool:
        """A cap is reached: the next BUILD session parks a `budget_exhausted` gate."""
        return self.budget.any_exhausted
