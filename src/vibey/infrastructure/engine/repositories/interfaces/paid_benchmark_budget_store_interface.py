# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `PaidBenchmarkBudgetStore` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.engine.services.interfaces.paid_benchmark_budget_interface import (
        PaidBenchmarkBudgetInterface,
    )


@runtime_checkable
class PaidBenchmarkBudgetStoreInterface(Protocol):
    def load(self) -> PaidBenchmarkBudgetInterface: ...

    def charge(self, amount_usd: float) -> PaidBenchmarkBudgetInterface: ...
