# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The stage-one tier transition: copy a window of raw rows into a sealed segment and read
it back (vibey#114; ADR-0123 decision 2, steps i to iv, proposed).

It removes no ledger row: the segment is an additional copy. A replay seals the same bytes,
which the store takes as a no-op, so a worker that dies between any two steps is retried
safely. Nothing in the composition root constructs it.
"""

from collections.abc import Sequence
from uuid import UUID

from vibey.application.engine.services.interfaces.ledger_range_reader_interface import (
    LedgerRangeReaderInterface,
)
from vibey.application.engine.services.interfaces.ledger_segment_store_interface import (
    LedgerSegmentStoreInterface,
)
from vibey.domain.engine.models.ledger_event import LedgerEvent
from vibey.domain.engine.services.interfaces.ledger_chain_interface import LedgerChainInterface
from vibey.domain.engine.services.interfaces.ledger_segment_interface import LedgerSegmentInterface
from vibey.domain.engine.services.ledger_chain import LedgerChain
from vibey.infrastructure.engine.models.tier_record_error import TierRecordError
from vibey.infrastructure.engine.repositories.ledger_repository import LedgerRepository
from vibey.infrastructure.engine.services.interfaces.ledger_segment_codec_interface import (
    LedgerSegmentCodecInterface,
)
from vibey.infrastructure.engine.services.interfaces.ledger_window_sealer_interface import (
    LedgerWindowSealerInterface,
)
from vibey.infrastructure.engine.services.ledger_segment_codec import LedgerSegmentCodec


class LedgerWindowSealer(LedgerWindowSealerInterface):
    def __init__(
        self,
        ledger: LedgerRangeReaderInterface,
        segments: LedgerSegmentStoreInterface,
        *,
        codec: LedgerSegmentCodecInterface = LedgerSegmentCodec.segment_codec(),
        chain: LedgerChainInterface | None = None,
    ) -> None:
        self._ledger = ledger
        self._segments = segments
        self._codec = codec
        self._chain = chain or LedgerChain()

    async def seal(
        self, project_id: UUID, *, first_seq: int, last_seq: int
    ) -> LedgerSegmentInterface:
        events = await self._ledger.range(project_id, from_seq=first_seq, to_seq=last_seq)
        where = f"{project_id}:{first_seq}-{last_seq}"
        if [event.seq for event in events] != list(range(first_seq, last_seq + 1)):
            raise TierRecordError(f"ledger window {where} is not whole: refusing to seal it short")
        prev_link = await self._link_before(project_id, first_seq)
        segment = self._codec.seal(project_id, events, prev_link=prev_link)
        await self._segments.put_segment(segment)
        await self._verify(project_id, segment, events)
        return segment

    async def _link_before(self, project_id: UUID, first_seq: int) -> str:
        """The chain link before `first_seq`: what the segment ending there recorded, or
        else derived from the rows themselves."""
        if first_seq == 1:
            return self._chain.genesis(project_id)
        before = first_seq - 1
        for held in await self._segments.segments(project_id, from_seq=before, to_seq=before):
            manifest = held.manifest
            if held.last_seq == before and manifest is not None:
                return manifest.end_link
        earlier = await self._ledger.range(project_id, from_seq=1, to_seq=before)
        verified = self._chain.verify(project_id, earlier)
        if len(earlier) != before or not verified.ok:
            raise TierRecordError(
                f"ledger {project_id} seqs 1-{before} do not verify: "
                "refusing to chain a segment to them"
            )
        return verified.head

    async def _verify(
        self, project_id: UUID, segment: LedgerSegmentInterface, events: Sequence[LedgerEvent]
    ) -> None:
        """Read the stored segment back and decode it: only that shows the copy holds."""
        held = await self._segments.segments(
            project_id, from_seq=segment.first_seq, to_seq=segment.last_seq
        )
        rows = LedgerRepository.event_rows()
        copied = tuple(
            rows.to_event(row) for stored in held for row in self._codec.open(project_id, stored)
        )
        manifests = [stored.manifest for stored in held]
        if copied != tuple(events) or manifests != [segment.manifest]:
            raise TierRecordError(
                f"ledger segment {project_id}:{segment.first_seq}-{segment.last_seq} "
                "did not read back as the rows it copied"
            )
