# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The deep verify of one segment; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.domain.engine.models.ledger_event import LedgerEvent
    from vibey.domain.engine.models.segment_walk_finding import SegmentWalkFinding
    from vibey.domain.engine.services.interfaces.ledger_segment_interface import (
        LedgerSegmentInterface,
    )


@runtime_checkable
class SegmentDeepVerifierInterface(Protocol):
    def verify(
        self, project_id: UUID, segment: LedgerSegmentInterface
    ) -> tuple[tuple[LedgerEvent, ...], tuple[SegmentWalkFinding, ...]]:
        """Decompress `segment` and check its records against its manifest (ADR-0122
        decision 7). The records are empty when it will not open."""
        ...
