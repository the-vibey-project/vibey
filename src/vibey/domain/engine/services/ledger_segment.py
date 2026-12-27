# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import hashlib
from dataclasses import dataclass
from typing import Self
from uuid import UUID

from vibey.domain.engine.models.segment_manifest import SegmentManifest
from vibey.domain.engine.services.interfaces.ledger_segment_interface import LedgerSegmentInterface


@dataclass(frozen=True, slots=True)
class LedgerSegment(LedgerSegmentInterface):
    """Seqs `first_seq`..`last_seq` of one project, sealed under `codec`."""

    project_id: UUID
    first_seq: int
    last_seq: int
    codec: str
    digest: str
    data: bytes
    manifest: SegmentManifest | None = None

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
        cls,
        *,
        project_id: UUID,
        first_seq: int,
        last_seq: int,
        codec: str,
        data: bytes,
        manifest: SegmentManifest | None = None,
    ) -> Self:
        """The segment for `data`, its digest computed here and nowhere else."""
        return cls(
            project_id=project_id,
            first_seq=first_seq,
            last_seq=last_seq,
            codec=codec,
            digest=hashlib.sha256(data).hexdigest(),
            data=data,
            manifest=manifest,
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
