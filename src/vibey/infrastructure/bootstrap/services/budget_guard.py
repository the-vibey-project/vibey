# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import threading

from vibey.infrastructure.bootstrap.models._budget_state import _BudgetState
from vibey.infrastructure.bootstrap.models.budget_check import BudgetCheck
from vibey.infrastructure.bootstrap.services.counters import Counters
from vibey.infrastructure.bootstrap.services.interfaces.budget_guard_interface import (
    BudgetGuardInterface,
)


class BudgetGuard(BudgetGuardInterface):
    """Per-project/period spend cap (Denial-of-Wallet defense)."""

    def __init__(self) -> None:
        self._budgets: dict[tuple[str, str], _BudgetState] = {}
        self._lock = threading.Lock()

    def set_budget(self, project: str, period: str, budget_usd: float) -> None:
        with self._lock:
            self._budgets[(project, period)] = _BudgetState(budget_usd=budget_usd)

    def check(self, project: str, period: str, estimated_usd: float) -> BudgetCheck:
        with self._lock:
            state = self._budgets.get((project, period), _BudgetState(budget_usd=float("inf")))
            remaining = state.budget_usd - state.spent_usd - state.reserved_usd
            allowed = estimated_usd <= remaining
        if not allowed:
            Counters.bump_counter("governance.budget.denied")
        return BudgetCheck(allowed=allowed, remaining_usd=max(0.0, remaining), period=period)

    def commit(self, project: str, period: str, actual_usd: float) -> None:
        with self._lock:
            key = (project, period)
            if key not in self._budgets:
                self._budgets[key] = _BudgetState(budget_usd=float("inf"))
            self._budgets[key].spent_usd += actual_usd
            self._budgets[key].reserved_usd = max(0.0, self._budgets[key].reserved_usd - actual_usd)
        Counters.bump_counter("governance.budget.committed", int(actual_usd * 1000))
