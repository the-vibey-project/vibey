# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Durable global spend guard for paid-model benchmarking."""

from __future__ import annotations

from dataclasses import dataclass

from vibey.infrastructure.engine.services.interfaces.paid_benchmark_budget_interface import (
    PaidBenchmarkBudgetInterface,
)


@dataclass(frozen=True, slots=True)
class PaidBenchmarkBudget(PaidBenchmarkBudgetInterface):
    """A monotonic total cap; sovereign calls never consume it."""

    cap_usd: float = 20.0
    spent_usd: float = 0.0

    @property
    def remaining_usd(self) -> float:
        return max(self.cap_usd - self.spent_usd, 0.0)

    def authorize(self, estimate_usd: float) -> bool:
        return estimate_usd >= 0 and estimate_usd <= self.remaining_usd

    def charge(self, amount_usd: float) -> PaidBenchmarkBudget:
        if amount_usd < 0 or amount_usd > self.remaining_usd:
            raise ValueError("paid benchmark charge exceeds the global budget")
        return PaidBenchmarkBudget(self.cap_usd, self.spent_usd + amount_usd)
