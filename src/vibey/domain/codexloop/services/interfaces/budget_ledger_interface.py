# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `BudgetLedger` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from datetime import timedelta
from typing import Protocol, runtime_checkable


@runtime_checkable
class BudgetLedgerInterface(Protocol):
    @property
    def turns(self) -> int: ...

    @property
    def dollars(self) -> float: ...

    @property
    def elapsed(self) -> timedelta: ...

    def record(self, turns: int = ..., dollars: float = ..., elapsed: timedelta = ...) -> None: ...

    def exceeded(self) -> str | None: ...
