# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""Sealed ledger segments (vibey#114): verified copies of contiguous runs of one project's
events, stored once, never rewritten or removed, and read back by seq range."""

from __future__ import annotations

from typing import Protocol, runtime_checkable
from uuid import UUID

from vibey.domain.engine.services.interfaces.ledger_segment_interface import LedgerSegmentInterface


@runtime_checkable
class LedgerSegmentStoreInterface(Protocol):
    """Where sealed segments live. Every implementation satisfies
    `tests/contracts/test_ledger_segment_store_contract.py`."""

    async def put_segment(self, segment: LedgerSegmentInterface) -> None:
        """Store `segment`.

        Storing the same seal again (same project, range, codec and digest) is a no-op, so a
        replayed job is safe. A segment whose data does not hash to its digest raises
        `ValueError` ("does not hash to its digest") and stores nothing. Any other segment
        overlapping its range raises `LedgerSegmentConflict` and stores nothing: a sealed
        segment is never replaced.
        """
        ...

    async def segments(
        self, project_id: UUID, *, from_seq: int, to_seq: int
    ) -> tuple[LedgerSegmentInterface, ...]:
        """Every segment of `project_id` overlapping `from_seq`..`to_seq`, by first_seq."""
        ...

    async def segments_for_project(self, project_id: UUID) -> tuple[LedgerSegmentInterface, ...]:
        """Every segment of `project_id`, by first_seq."""
        ...
