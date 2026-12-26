# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""One ordered answer across the raw ledger and its sealed segments (vibey#114).

Raw rows win: they are the hot tier, read with no decompression, and a segment is only ever
a verified copy of rows that were raw. A segment is opened only when it covers a requested
seq the raw rows lack. The row mapper is the one every reader of the ledger shares, passed
in by the repository that will build this, so this module never imports it back."""

from collections.abc import Sequence
from operator import attrgetter
from uuid import UUID

from vibey.domain.engine.models.ledger_event import LedgerEvent
from vibey.domain.engine.services.interfaces.ledger_segment_interface import LedgerSegmentInterface
from vibey.infrastructure.engine.models.event_row_mapper import EventRowMapper
from vibey.infrastructure.engine.services.interfaces.ledger_segment_codec_interface import (
    LedgerSegmentCodecInterface,
)
from vibey.infrastructure.engine.services.interfaces.tiered_event_merger_interface import (
    TieredEventMergerInterface,
)
from vibey.infrastructure.engine.services.ledger_segment_codec import LedgerSegmentCodec


class TieredEventMerger(TieredEventMergerInterface):
    LAST_SEQ = 2**63 - 1
    """The largest `event.seq` PostgreSQL holds (bigint): the upper bound of a whole-project read."""

    def __init__(
        self,
        rows: EventRowMapper,
        *,
        codec: LedgerSegmentCodecInterface = LedgerSegmentCodec.segment_codec(),
    ) -> None:
        self._rows = rows
        self._codec = codec

    def merge(
        self,
        project_id: UUID,
        raw: Sequence[LedgerEvent],
        segments: Sequence[LedgerSegmentInterface],
        *,
        from_seq: int,
        to_seq: int,
    ) -> tuple[LedgerEvent, ...]:
        found = {event.seq: event for event in raw if from_seq <= event.seq <= to_seq}
        for segment in sorted(segments, key=attrgetter("first_seq")):
            low, high = max(segment.first_seq, from_seq), min(segment.last_seq, to_seq)
            if low > high or all(seq in found for seq in range(low, high + 1)):
                continue
            # A needed segment that will not open raises: a gap is never silently skipped.
            for row in self._codec.open(project_id, segment):
                event = self._rows.to_event(row)
                if low <= event.seq <= high and event.seq not in found:
                    found[event.seq] = event
        return tuple(found[seq] for seq in sorted(found))
