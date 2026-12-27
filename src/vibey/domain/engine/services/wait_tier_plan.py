# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Sequence
from datetime import timedelta

from vibey.domain.engine.services.interfaces.wait_tier_plan_interface import WaitTierPlanInterface


class WaitTierPlan(WaitTierPlanInterface):
    def __init__(self, tiers_seconds: Sequence[int]) -> None:
        tiers = tuple(tiers_seconds)
        if not tiers:
            raise ValueError("a wait-tier plan needs at least one tier")
        if any(t < 1 for t in tiers):
            raise ValueError(f"every wait tier must be at least 1 second, got {tiers}")
        if any(later <= earlier for earlier, later in zip(tiers, tiers[1:], strict=False)):
            raise ValueError(f"wait tiers must be strictly ascending, got {tiers}")
        self._tiers = tiers

    @property
    def tiers_seconds(self) -> tuple[int, ...]:
        return self._tiers

    def choose(self, remaining: timedelta) -> int | None:
        seconds = remaining.total_seconds()
        if seconds <= 0:
            return None
        fitting = [tier for tier in self._tiers if tier <= seconds]
        return fitting[-1] if fitting else self._tiers[0]
