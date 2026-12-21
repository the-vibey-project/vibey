# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A sealed ledger segment: one verified copy of a contiguous run of one project's events
(vibey#114).

The storage tiers keep older events as segments. A segment names its `codec` -- the whole
encoding of `data`, so a reader knows how to open it -- and carries `digest`, the SHA-256
of `data` exactly as stored. `intact` recomputes that hash, so a segment is checked
without decompressing it. What `data` holds is the codec's business; this value guards
only the range, the codec name and the digest.
"""

import hashlib
from dataclasses import dataclass
from typing import Self
from uuid import UUID

from vibey.domain.engine.errors import VibeyError
from vibey.domain.engine.interfaces.ledger_segment_interface import LedgerSegmentInterface


class LedgerSegmentConflict(VibeyError):
    """A different sealed segment already holds part of this seq range.

    An exception type, so it has no interface beside it: a `Protocol` cannot be raised or
    caught, and the seam an error crosses is its type.
    """

    def __init__(self, project_id: UUID, first_seq: int, last_seq: int) -> None:
        self.project_id = project_id
        self.first_seq = first_seq
        self.last_seq = last_seq
        super().__init__(
            f"ledger segment {project_id}:{first_seq}-{last_seq} overlaps a different "
            "sealed segment; a sealed segment is never replaced"
        )


@dataclass(frozen=True, slots=True)
class LedgerSegment:
    """Seqs `first_seq`..`last_seq` of one project, sealed under `codec`."""

    project_id: UUID
    first_seq: int
    last_seq: int
    codec: str
    digest: str
    data: bytes

    def __post_init__(self) -> None:
        if self.first_seq < 1 or self.last_seq < self.first_seq:
            raise ValueError(
                "a ledger segment covers first_seq >= 1 through last_seq >= first_seq, "
                f"not {self.first_seq}-{self.last_seq}"
            )
        if not self.codec:
            raise ValueError("a ledger segment names its codec")

    @classmethod
    def seal(
        cls, *, project_id: UUID, first_seq: int, last_seq: int, codec: str, data: bytes
    ) -> Self:
        """The segment for `data`, its digest computed here and nowhere else."""
        return cls(
            project_id=project_id,
            first_seq=first_seq,
            last_seq=last_seq,
            codec=codec,
            digest=hashlib.sha256(data).hexdigest(),
            data=data,
        )

    @property
    def record_count(self) -> int:
        return self.last_seq - self.first_seq + 1

    @property
    def intact(self) -> bool:
        """True while `data` still hashes to `digest`. Needs no decompression."""
        return hashlib.sha256(self.data).hexdigest() == self.digest

    def overlaps(self, first_seq: int, last_seq: int) -> bool:
        """True when any seq of `first_seq`..`last_seq` (inclusive) is in this segment."""
        return self.first_seq <= last_seq and first_seq <= self.last_seq

    def same_seal(self, other: LedgerSegmentInterface) -> bool:
        """Same project, range, codec and digest: storing `other` again is a replay."""
        return (
            self.project_id,
            self.first_seq,
            self.last_seq,
            self.codec,
            self.digest,
        ) == (other.project_id, other.first_seq, other.last_seq, other.codec, other.digest)
