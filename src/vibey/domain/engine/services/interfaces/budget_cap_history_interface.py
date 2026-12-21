# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Iterable
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.cap_history_entry import CapHistoryEntry
    from vibey.domain.engine.models.ledger_event import LedgerEvent


@runtime_checkable
class BudgetCapHistoryInterface(Protocol):
    """Every change to a project's caps, oldest first, from `trusted` ledger events."""

    def entries(self, events: Iterable[LedgerEvent]) -> tuple[CapHistoryEntry, ...]: ...
