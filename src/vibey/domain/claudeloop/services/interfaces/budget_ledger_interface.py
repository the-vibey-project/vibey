# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `BudgetLedger` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class BudgetLedgerInterface(Protocol):
    def spend_turn(self, *, dollars: float = ...) -> BudgetLedgerInterface: ...

    def spend_attempt(self) -> BudgetLedgerInterface: ...

    @property
    def turns_exhausted(self) -> bool: ...

    @property
    def dollars_exhausted(self) -> bool: ...

    @property
    def attempts_exhausted(self) -> bool: ...

    @property
    def any_exhausted(self) -> bool: ...
