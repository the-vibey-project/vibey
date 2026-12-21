# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `BudgetGuard` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.bootstrap.models.budget_check import BudgetCheck


@runtime_checkable
class BudgetGuardInterface(Protocol):
    def set_budget(self, project: str, period: str, budget_usd: float) -> None: ...

    def check(self, project: str, period: str, estimated_usd: float) -> BudgetCheck: ...

    def commit(self, project: str, period: str, actual_usd: float) -> None: ...
