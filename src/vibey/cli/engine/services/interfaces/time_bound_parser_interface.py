# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contracts behind `vibey ledger search`.

Mirrors `vibey/cli/ledger_search.py` (ADR-0016). Interfaces declare; they never
consume. The domain types the seams are declared over are imported under
TYPE_CHECKING only.
"""

from __future__ import annotations

from datetime import datetime
from typing import Protocol, runtime_checkable


@runtime_checkable
class TimeBoundParserInterface(Protocol):
    """Reads a `--since` / `--until` value into an instant."""

    def parse(self, value: str) -> datetime:
        """Always timezone-aware. Raises `InvalidLedgerQuery` on unreadable input."""
        ...
