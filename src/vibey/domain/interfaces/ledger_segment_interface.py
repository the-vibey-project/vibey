# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The contract for a sealed ledger segment.

Mirrors `vibey/domain/ledger_segment.py` (ADR-0016). Interfaces declare; they never
consume. `UUID` is imported under TYPE_CHECKING only.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from uuid import UUID


@runtime_checkable
class LedgerSegmentInterface(Protocol):
    """One verified copy of a contiguous run of one project's events."""

    @property
    def project_id(self) -> UUID: ...

    @property
    def first_seq(self) -> int: ...

    @property
    def last_seq(self) -> int: ...

    @property
    def codec(self) -> str: ...

    @property
    def digest(self) -> str: ...

    @property
    def data(self) -> bytes: ...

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
