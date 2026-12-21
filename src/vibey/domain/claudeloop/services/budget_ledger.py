# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass, replace

from vibey.domain.claudeloop.models.budget import Budget
from vibey.domain.claudeloop.services.interfaces.budget_ledger_interface import (
    BudgetLedgerInterface,
)


@dataclass(frozen=True, slots=True)
class BudgetLedger(BudgetLedgerInterface):
    """Tracks consumption against a Budget. Immutable — every spend returns a new
    ledger, so the run loop's state transitions stay pure and testable."""

    budget: Budget
    turns_spent: int = 0
    dollars_spent: float = 0.0
    attempts_spent: int = 0

    def spend_turn(self, *, dollars: float = 0.0) -> BudgetLedger:
        return replace(
            self,
            turns_spent=self.turns_spent + 1,
            dollars_spent=self.dollars_spent + dollars,
        )

    def spend_attempt(self) -> BudgetLedger:
        return replace(self, attempts_spent=self.attempts_spent + 1)

    @property
    def turns_exhausted(self) -> bool:
        return self.budget.max_turns is not None and self.turns_spent >= self.budget.max_turns

    @property
    def dollars_exhausted(self) -> bool:
        return self.budget.max_dollars is not None and self.dollars_spent >= self.budget.max_dollars

    @property
    def attempts_exhausted(self) -> bool:
        return (
            self.budget.max_attempts is not None and self.attempts_spent >= self.budget.max_attempts
        )

    @property
    def any_exhausted(self) -> bool:
        return self.turns_exhausted or self.dollars_exhausted or self.attempts_exhausted
