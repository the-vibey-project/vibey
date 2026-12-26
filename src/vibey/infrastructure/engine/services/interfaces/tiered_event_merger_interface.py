# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `TieredEventMerger` offers; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.domain.engine.models.ledger_event import LedgerEvent
    from vibey.domain.engine.services.interfaces.ledger_segment_interface import (
        LedgerSegmentInterface,
    )


@runtime_checkable
class TieredEventMergerInterface(Protocol):
    """Raw rows and sealed segments as one ordered answer; raw rows win and a segment is
    opened only for a seq they lack."""

    def merge(
        self,
        project_id: UUID,
        raw: Sequence[LedgerEvent],
        segments: Sequence[LedgerSegmentInterface],
        *,
        from_seq: int,
        to_seq: int,
    ) -> tuple[LedgerEvent, ...]: ...
