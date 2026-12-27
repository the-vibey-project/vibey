# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `PaidBenchmarkBudget` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class PaidBenchmarkBudgetInterface(Protocol):
    @property
    def remaining_usd(self) -> float: ...

    def authorize(self, estimate_usd: float) -> bool: ...

    def charge(self, amount_usd: float) -> PaidBenchmarkBudgetInterface: ...
