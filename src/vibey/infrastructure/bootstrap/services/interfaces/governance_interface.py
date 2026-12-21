# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Governance` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.bootstrap.models.budget_check import BudgetCheck
    from vibey.infrastructure.bootstrap.services.interfaces.budget_guard_interface import (
        BudgetGuardInterface,
    )
    from vibey.infrastructure.bootstrap.services.interfaces.usage_tracker_interface import (
        UsageTrackerInterface,
    )


@runtime_checkable
class GovernanceInterface(Protocol):
    @staticmethod
    def budget_guard(
        project: str, period: str, estimated_usd: float, *, guard: BudgetGuardInterface | None = ...
    ) -> BudgetCheck: ...

    @staticmethod
    def track_usage(
        service: str, units: float, unit_type: str, *, tracker: UsageTrackerInterface | None = ...
    ) -> None: ...
