# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contract for sealing a contiguous run of one project's events into one segment."""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.domain.engine.models.ledger_event import LedgerEvent
    from vibey.domain.engine.services.interfaces.ledger_segment_interface import (
        LedgerSegmentInterface,
    )


@runtime_checkable
class LedgerSegmentCodecInterface(Protocol):
    """One named segment format."""

    @property
    def name(self) -> str:
        """The codec name it seals under and opens."""
        ...

    def seal(
        self, project_id: UUID, events: Sequence[LedgerEvent], *, prev_link: str | None = None
    ) -> LedgerSegmentInterface:
        """The segment for `events`; `ValueError` unless they are one contiguous run.

        It carries a manifest when the chain link before it is known: `prev_link`, or
        genesis for a run starting at seq 1."""
        ...

    def open(self, project_id: UUID, segment: LedgerSegmentInterface) -> tuple[dict[str, Any], ...]:
        """The segment's rows, shaped like `event` rows; `TierRecordError` if unsound."""
        ...
