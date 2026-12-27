# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `BudgetLedger` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class BudgetLedgerInterface(Protocol):
    @property
    def turns_exhausted(self) -> bool:
        """The turn cap is set and the cycle's turns have reached it."""
        ...

    @property
    def dollars_exhausted(self) -> bool:
        """The dollar cap is set and the cycle's spend has reached it."""
        ...

    @property
    def any_exhausted(self) -> bool: ...

    def would_exceed(self, projected: float) -> bool:
        """Checked before an effort escalation, not after: the escalation ladder is the mechanism most likely to cause a cost snowball, so the cap is evaluated on the projection, not the outcome."""
        ...

    def spend(self, *, turns: int = ..., dollars: float = ...) -> BudgetLedgerInterface: ...
