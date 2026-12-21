# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Governance` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.bootstrap.models.budget_check import BudgetCheck


@runtime_checkable
class GovernanceInterface(Protocol):
    @staticmethod
    def budget_guard(
        project: str, period: str, estimated_usd: float, *, guard: Any = ...
    ) -> BudgetCheck: ...

    @staticmethod
    def track_usage(service: str, units: float, unit_type: str, *, tracker: Any = ...) -> None: ...
