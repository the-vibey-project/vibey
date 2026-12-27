# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `LedgerRef` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.ledger_event import LedgerEvent


@runtime_checkable
class LedgerRefInterface(Protocol):
    @classmethod
    def covering(cls, events: Sequence[LedgerEvent], *, uri: str) -> LedgerRefInterface:
        """The reference to exactly these events -- what rule R6 recomputes and compares: the first and last sequence number, how many, and their digest. An empty range is zeros over the empty digest."""
        ...
