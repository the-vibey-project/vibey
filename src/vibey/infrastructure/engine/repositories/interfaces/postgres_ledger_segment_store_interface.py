# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `PostgresLedgerSegmentStore` offers; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Protocol, runtime_checkable

from vibey.application.engine.services.interfaces.ledger_segment_store_interface import (
    LedgerSegmentStoreInterface,
)
from vibey.domain.engine.services.interfaces.ledger_segment_interface import LedgerSegmentInterface


@runtime_checkable
class PostgresLedgerSegmentStoreInterface(LedgerSegmentStoreInterface, Protocol):
    """The PostgreSQL implementation of the sealed-segment port (vibey#114)."""

    def segment_of(self, row: Mapping[str, Any]) -> LedgerSegmentInterface:
        """One `ledger_segment` row as the segment it stores."""
        ...
