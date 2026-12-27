# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `LedgerWindowSealer` offers; interfaces declare, they never consume."""

from typing import Protocol, runtime_checkable
from uuid import UUID

from vibey.domain.engine.services.interfaces.ledger_segment_interface import LedgerSegmentInterface


@runtime_checkable
class LedgerWindowSealerInterface(Protocol):
    async def seal(
        self, project_id: UUID, *, first_seq: int, last_seq: int
    ) -> LedgerSegmentInterface:
        """Store a verified segment copy of seqs `first_seq`..`last_seq`. Removes nothing."""
        ...
