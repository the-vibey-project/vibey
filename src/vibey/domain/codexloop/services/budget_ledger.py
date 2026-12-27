# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from datetime import timedelta

from vibey.domain.codexloop.models.budget import Budget
from vibey.domain.codexloop.models.configuration_error import ConfigurationError
from vibey.domain.codexloop.services.interfaces.budget_ledger_interface import BudgetLedgerInterface


class BudgetLedger(BudgetLedgerInterface):
    """Accumulates usage against a :class:`Budget`. Counters never decrease."""

    def __init__(self, budget: Budget) -> None:
        self._budget = budget
        self._turns = 0
        self._dollars = 0.0
        self._elapsed = Budget._ZERO

    @property
    def turns(self) -> int:
        return self._turns

    @property
    def dollars(self) -> float:
        return self._dollars

    @property
    def elapsed(self) -> timedelta:
        return self._elapsed

    def record(
        self, turns: int = 0, dollars: float = 0.0, elapsed: timedelta = Budget._ZERO
    ) -> None:
        if turns < 0 or dollars < 0 or elapsed < Budget._ZERO:
            raise ConfigurationError("budget ledger cannot decrease")
        self._turns += turns
        self._dollars += dollars
        self._elapsed += elapsed

    def exceeded(self) -> str | None:
        budget = self._budget
        if budget.max_turns is not None and self._turns >= budget.max_turns:
            return "turns"
        if budget.max_dollars is not None and self._dollars >= budget.max_dollars:
            return "dollars"
        if budget.max_wall_clock is not None and self._elapsed >= budget.max_wall_clock:
            return "wall_clock"
        return None
