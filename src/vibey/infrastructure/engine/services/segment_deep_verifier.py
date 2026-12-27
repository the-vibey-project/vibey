# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The deep verify of one sealed segment (vibey#114; ADR-0122 decision 7, proposed):
decompress it, walk its chain from the manifest's links, and check the plaintext digest and
the per-record digests the manifest claims."""

from __future__ import annotations

import hashlib
from uuid import UUID

from vibey.domain.engine.models.ledger_event import LedgerEvent
from vibey.domain.engine.models.segment_walk_finding import SegmentWalkFinding
from vibey.domain.engine.models.segment_walk_finding_kind import SegmentWalkFindingKind
from vibey.domain.engine.services.interfaces.ledger_chain_interface import LedgerChainInterface
from vibey.domain.engine.services.interfaces.ledger_segment_interface import LedgerSegmentInterface
from vibey.domain.engine.services.ledger_chain import LedgerChain
from vibey.infrastructure.engine.models.event_row_mapper import EventRowMapper
from vibey.infrastructure.engine.models.tier_record_error import TierRecordError
from vibey.infrastructure.engine.repositories.ledger_repository import LedgerRepository
from vibey.infrastructure.engine.services.interfaces.ledger_lines_interface import (
    LedgerLinesInterface,
)
from vibey.infrastructure.engine.services.interfaces.ledger_segment_codec_interface import (
    LedgerSegmentCodecInterface,
)
from vibey.infrastructure.engine.services.interfaces.segment_deep_verifier_interface import (
    SegmentDeepVerifierInterface,
)
from vibey.infrastructure.engine.services.ledger_lines import LedgerLines
from vibey.infrastructure.engine.services.ledger_segment_codec import LedgerSegmentCodec


class SegmentDeepVerifier(SegmentDeepVerifierInterface):
    def __init__(
        self,
        *,
        codec: LedgerSegmentCodecInterface = LedgerSegmentCodec.segment_codec(),
        lines: LedgerLinesInterface = LedgerLines.ledger_lines(),
        rows: EventRowMapper | None = None,
        chain: LedgerChainInterface | None = None,
    ) -> None:
        self._codec = codec
        self._lines = lines
        self._rows = rows or LedgerRepository.event_rows()
        self._chain = chain or LedgerChain()

    def verify(
        self, project_id: UUID, segment: LedgerSegmentInterface
    ) -> tuple[tuple[LedgerEvent, ...], tuple[SegmentWalkFinding, ...]]:
        kind = SegmentWalkFindingKind.RECORDS
        first = segment.first_seq
        try:
            events = tuple(
                self._rows.to_event(row) for row in self._codec.open(project_id, segment)
            )
        except TierRecordError as exc:
            return (), (SegmentWalkFinding(kind, first, str(exc)),)
        manifest = segment.manifest
        if manifest is None:
            return events, (SegmentWalkFinding(kind, first, "carries no manifest"),)
        verified = self._chain.verify(
            project_id,
            events,
            prev_link=manifest.prev_link,
            anchors={segment.last_seq: manifest.end_link},
        )
        findings = [SegmentWalkFinding(kind, f.seq, f.detail) for f in verified.findings]
        plaintext = "".join(self._lines.encode(event) + "\n" for event in events).encode("utf-8")
        if hashlib.sha256(plaintext).hexdigest() != manifest.plaintext_digest:
            detail = "the records do not hash to the manifest's plaintext digest"
            findings.append(SegmentWalkFinding(kind, first, detail))
        if tuple((event.seq, event.digest) for event in events) != manifest.event_digests:
            detail = "the record digests differ from the manifest's"
            findings.append(SegmentWalkFinding(kind, first, detail))
        return events, tuple(findings)
