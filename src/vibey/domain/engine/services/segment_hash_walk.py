# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The hash walk over a project's sealed segments (vibey#114; ADR-0122 decision 7,
proposed). Nothing is decompressed: it proves the stored bytes and the order of the
manifests. That the bytes decompress to the records the links claim is the deep verify,
which the sealer runs.
"""

from collections.abc import Sequence
from operator import attrgetter
from uuid import UUID

from vibey.domain.engine.models.ledger_event import LedgerEvent
from vibey.domain.engine.models.segment_walk import SegmentWalk
from vibey.domain.engine.models.segment_walk_finding import SegmentWalkFinding
from vibey.domain.engine.models.segment_walk_finding_kind import SegmentWalkFindingKind
from vibey.domain.engine.services.interfaces.ledger_chain_interface import LedgerChainInterface
from vibey.domain.engine.services.interfaces.ledger_segment_interface import LedgerSegmentInterface
from vibey.domain.engine.services.interfaces.segment_hash_walk_interface import (
    SegmentHashWalkInterface,
)
from vibey.domain.engine.services.ledger_chain import LedgerChain


class SegmentHashWalk(SegmentHashWalkInterface):
    def __init__(self, chain: LedgerChainInterface | None = None) -> None:
        self._chain = chain or LedgerChain()

    def walk(
        self,
        project_id: UUID,
        segments: Sequence[LedgerSegmentInterface],
        *,
        raw_tail: Sequence[LedgerEvent] = (),
    ) -> SegmentWalk:
        findings: list[SegmentWalkFinding] = []
        last_seq = 0
        # None after a segment that cannot say where it ended: the next link is unchecked,
        # and the finding that lost it already fails the walk.
        link: str | None = self._chain.genesis(project_id)
        for segment in sorted(segments, key=attrgetter("first_seq")):
            findings.extend(self._segment_findings(project_id, segment, last_seq, link))
            last_seq = max(last_seq, segment.last_seq)
            link = None if segment.manifest is None else segment.manifest.end_link
        findings.extend(self._tail_findings(project_id, raw_tail, last_seq, link))
        return SegmentWalk(last_seq=last_seq, findings=tuple(findings))

    def _segment_findings(
        self,
        project_id: UUID,
        segment: LedgerSegmentInterface,
        last_seq: int,
        link: str | None,
    ) -> list[SegmentWalkFinding]:
        kind = SegmentWalkFindingKind
        first = segment.first_seq
        found: list[tuple[SegmentWalkFindingKind, str]] = []
        if segment.project_id != project_id:
            found.append((kind.FOREIGN_PROJECT, f"belongs to project {segment.project_id}"))
        if not segment.intact:
            found.append((kind.STORED_BYTES, "the stored bytes do not hash to the digest"))
        if first != last_seq + 1:
            found.append((kind.RANGE_GAP, f"starts at {first}, not {last_seq + 1}"))
        manifest = segment.manifest
        if manifest is None:
            found.append((kind.NO_MANIFEST, "carries no manifest"))
        else:
            if manifest.chain_scheme != self._chain.scheme:
                found.append((kind.CHAIN_SCHEME, f"chained under {manifest.chain_scheme!r}"))
            if link is not None and manifest.prev_link != link:
                found.append((kind.LINK_MISMATCH, "prev_link is not the link before it"))
            covered = [seq for seq, _ in manifest.event_digests]
            if covered != list(range(first, segment.last_seq + 1)):
                found.append((kind.MANIFEST_RANGE, "event_digests does not cover the range"))
        return [SegmentWalkFinding(what, first, detail) for what, detail in found]

    def _tail_findings(
        self,
        project_id: UUID,
        raw_tail: Sequence[LedgerEvent],
        last_seq: int,
        link: str | None,
    ) -> list[SegmentWalkFinding]:
        # Stage one keeps the raw rows of a sealed range; only what follows it is the tail.
        tail = sorted((e for e in raw_tail if e.seq > last_seq), key=attrgetter("seq"))
        if not tail or link is None:
            return []
        kind = SegmentWalkFindingKind.RAW_TAIL
        verified = self._chain.verify(project_id, tail, prev_link=link)
        found = [SegmentWalkFinding(kind, f.seq, f.detail) for f in verified.findings]
        if tail[0].seq != last_seq + 1:
            detail = f"the raw tail starts at {tail[0].seq}, not {last_seq + 1}"
            found.append(SegmentWalkFinding(kind, tail[0].seq, detail))
        return found
