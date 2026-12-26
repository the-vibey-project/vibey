# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `PostgresLedgerSegmentStore` offers; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from vibey.application.engine.services.interfaces.ledger_segment_store_interface import (
    LedgerSegmentStoreInterface,
)


@runtime_checkable
class PostgresLedgerSegmentStoreInterface(LedgerSegmentStoreInterface, Protocol):
    """The PostgreSQL implementation of the sealed-segment port (vibey#114)."""
