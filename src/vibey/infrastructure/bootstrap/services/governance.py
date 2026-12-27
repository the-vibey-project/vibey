# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import functools

from vibey.infrastructure.bootstrap.models.budget_check import BudgetCheck
from vibey.infrastructure.bootstrap.services.budget_guard import BudgetGuard
from vibey.infrastructure.bootstrap.services.interfaces.governance_interface import (
    GovernanceInterface,
)
from vibey.infrastructure.bootstrap.services.usage_tracker import UsageTracker


class Governance(GovernanceInterface):
    """Governance — budget guards and usage tracking."""

    @classmethod
    @functools.cache
    def _default_guard_instance(cls) -> BudgetGuard:
        return BudgetGuard()

    @staticmethod
    def budget_guard(
        project: str,
        period: str,
        estimated_usd: float,
        *,
        guard: BudgetGuard | None = None,
    ) -> BudgetCheck:
        return (guard or Governance._default_guard_instance()).check(project, period, estimated_usd)

    @classmethod
    @functools.cache
    def _default_tracker_instance(cls) -> UsageTracker:
        return UsageTracker()

    @staticmethod
    def track_usage(
        service: str, units: float, unit_type: str, *, tracker: UsageTracker | None = None
    ) -> None:
        (tracker or Governance._default_tracker_instance()).track(service, units, unit_type)
