# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contracts behind pairing devices and recording it in the ledger.

Mirrors `vibey/infrastructure/hub/pairing.py` and `pairing_ledger.py` (ADR-0016).
Interfaces declare; they never consume.
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.event_kind import EventKind


@runtime_checkable
class PairingLedgerInterface(Protocol):
    """Appends a pairing or revocation event to every project's ledger, atomically."""

    async def record(self, kind: EventKind, payload: Mapping[str, object], at: datetime) -> int:
        """Appends the event everywhere; the number of projects written."""
        ...
