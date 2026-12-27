# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `SegmentHashWalk` offers; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.domain.engine.models.ledger_event import LedgerEvent
    from vibey.domain.engine.models.segment_walk import SegmentWalk
    from vibey.domain.engine.services.interfaces.ledger_segment_interface import (
        LedgerSegmentInterface,
    )


@runtime_checkable
class SegmentHashWalkInterface(Protocol):
    """Verifies sealed segments without decompressing them."""

    def walk(
        self,
        project_id: UUID,
        segments: Sequence[LedgerSegmentInterface],
        *,
        raw_tail: Sequence[LedgerEvent] = ...,
    ) -> SegmentWalk:
        """Every disagreement among the segments, and between them and the raw tail."""
        ...
