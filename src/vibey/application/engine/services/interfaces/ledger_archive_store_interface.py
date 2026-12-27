# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The archive tier on the blob surface; interfaces declare, they never consume."""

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
class LedgerArchiveStoreInterface(Protocol):
    async def put(
        self, bucket: str, project_id: UUID, segments: Sequence[LedgerSegmentInterface]
    ) -> int:
        """Store `segments`, given in seq order from seq 1, and return how many were new.

        Every object is read back after it is written. Storing the same segments again
        writes nothing. An object that differs from what would be written raises
        `LedgerArchiveError` and is left as it is."""
        ...

    async def read(self, bucket: str, project_id: UUID) -> LedgerArchiveContents:
        """Every archived segment of `project_id` from seq 1, with what is wrong with the
        stored objects."""
        ...

    async def archived_through(self, bucket: str, project_id: UUID) -> int:
        """The last seq the archive's head names, 0 when nothing is archived. A claim read
        from one object: `read` and a hash walk prove it."""
        ...
