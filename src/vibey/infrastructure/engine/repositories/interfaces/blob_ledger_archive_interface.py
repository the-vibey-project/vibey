# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `BlobLedgerArchive` offers; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.application.engine.models.ledger_archive_contents import LedgerArchiveContents
    from vibey.domain.engine.services.interfaces.ledger_segment_interface import (
        LedgerSegmentInterface,
    )


@runtime_checkable
class BlobLedgerArchiveInterface(Protocol):
    async def put(
        self, bucket: str, project_id: UUID, segments: Sequence[LedgerSegmentInterface]
    ) -> int:
        """Store the segments, read each object back, and return how many were new."""
        ...

    async def read(self, bucket: str, project_id: UUID) -> LedgerArchiveContents:
        """The archived segments from seq 1."""
        ...

    async def archived_through(self, bucket: str, project_id: UUID) -> int:
        """The head's last seq, 0 with no head."""
        ...
