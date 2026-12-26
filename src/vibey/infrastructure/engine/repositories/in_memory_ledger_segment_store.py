# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""A complete in-memory reference implementation of the sealed-segment store port."""

from __future__ import annotations

from uuid import UUID

from vibey.application.engine.services.interfaces.ledger_segment_store_interface import (
    LedgerSegmentStoreInterface,
)
from vibey.domain.engine.models.ledger_segment_conflict import LedgerSegmentConflict
from vibey.domain.engine.services.interfaces.ledger_segment_interface import LedgerSegmentInterface
from vibey.infrastructure.engine.repositories.interfaces.in_memory_ledger_segment_store_interface import (
    InMemoryLedgerSegmentStoreInterface,
)


class InMemoryLedgerSegmentStore(InMemoryLedgerSegmentStoreInterface, LedgerSegmentStoreInterface):
    """A segment store that keeps what it is sealed with and offers no way to change it."""

    def __init__(self) -> None:
        self._segments: dict[UUID, dict[int, LedgerSegmentInterface]] = {}

    async def put_segment(self, segment: LedgerSegmentInterface) -> None:
        if not segment.intact:
            raise ValueError(
                f"ledger segment {segment.project_id}:{segment.first_seq}-{segment.last_seq} "
                "does not hash to its digest; refusing to store it"
            )
        held = self._segments.setdefault(segment.project_id, {})
        for other in held.values():
            if other.overlaps(segment.first_seq, segment.last_seq):
                if other.same_seal(segment):
                    return
                raise LedgerSegmentConflict(segment.project_id, segment.first_seq, segment.last_seq)
        held[segment.first_seq] = segment

    async def segments(
        self, project_id: UUID, *, from_seq: int, to_seq: int
    ) -> tuple[LedgerSegmentInterface, ...]:
        return tuple(
            s for s in await self.segments_for_project(project_id) if s.overlaps(from_seq, to_seq)
        )

    async def segments_for_project(self, project_id: UUID) -> tuple[LedgerSegmentInterface, ...]:
        held = self._segments.get(project_id, {})
        return tuple(held[first] for first in sorted(held))
