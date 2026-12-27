# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `BudgetCaps` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.services.interfaces.budget_cap_history_interface import (
        BudgetCapHistoryInterface,
    )
    from vibey.domain.engine.services.interfaces.cap_change_planner_interface import (
        CapChangePlannerInterface,
    )


@runtime_checkable
class BudgetCapsInterface(Protocol):
    @classmethod
    def cap_change_planner(cls) -> CapChangePlannerInterface: ...

    @classmethod
    def budget_cap_history(cls) -> BudgetCapHistoryInterface: ...
