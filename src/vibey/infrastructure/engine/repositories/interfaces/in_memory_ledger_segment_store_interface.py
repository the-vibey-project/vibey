# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contract for the in-memory sealed-segment store (vibey#776)."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from vibey.application.engine.services.interfaces.ledger_segment_store_interface import (
    LedgerSegmentStoreInterface,
)


@runtime_checkable
class InMemoryLedgerSegmentStoreInterface(LedgerSegmentStoreInterface, Protocol):
    """A `LedgerSegmentStore` that keeps its segments in this process."""
