# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contract for a sealed ledger segment.

Mirrors `vibey/domain/ledger_segment.py` (ADR-0016). Interfaces declare; they never
consume. `UUID` is imported under TYPE_CHECKING only.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.domain.engine.models.segment_manifest import SegmentManifest


@runtime_checkable
class LedgerSegmentInterface(Protocol):
    """One verified copy of a contiguous run of one project's events."""

    project_id: UUID

    first_seq: int

    last_seq: int

    codec: str

    digest: str

    data: bytes

    manifest: SegmentManifest | None
    """What the walk reads instead of `data`; None on a segment that cannot be walked."""

    @property
    def record_count(self) -> int: ...

    @property
    def intact(self) -> bool:
        """True while `data` still hashes to `digest`. Needs no decompression."""
        ...

    def overlaps(self, first_seq: int, last_seq: int) -> bool:
        """True when any seq of `first_seq`..`last_seq` (inclusive) is in this segment."""
        ...

    def same_seal(self, other: LedgerSegmentInterface) -> bool:
        """Same project, range, codec and digest: storing `other` again is a replay."""
        ...
