# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The ledger's storage verbs: tiers, archive, verify, restore (vibey#114).

Everything here reads, or adds a copy. No ledger row and no segment is ever removed,
rewritten or retired.
"""

from __future__ import annotations

from collections.abc import Sequence
from uuid import UUID

from vibey.application.engine.models.ledger_archive_report import LedgerArchiveReport
from vibey.application.engine.models.ledger_restore_result import LedgerRestoreResult
from vibey.application.engine.models.ledger_tier_status import LedgerTierStatus
from vibey.application.engine.models.ledger_verify_report import LedgerVerifyReport
from vibey.application.engine.services.interfaces.ledger_archive_store_interface import (
    LedgerArchiveStoreInterface,
)
from vibey.application.engine.services.interfaces.ledger_range_reader_interface import (
    LedgerRangeReaderInterface,
)
from vibey.application.engine.services.interfaces.ledger_segment_store_interface import (
    LedgerSegmentStoreInterface,
)
from vibey.application.engine.services.interfaces.ledger_storage_interface import (
    LedgerStorageInterface,
)
from vibey.application.engine.services.interfaces.segment_deep_verifier_interface import (
    SegmentDeepVerifierInterface,
)
from vibey.domain.engine.models.ledger_event import LedgerEvent
from vibey.domain.engine.models.segment_walk_finding import SegmentWalkFinding
from vibey.domain.engine.models.segment_walk_finding_kind import SegmentWalkFindingKind
from vibey.domain.engine.services.interfaces.ledger_rotation_policy_interface import (
    LedgerRotationPolicyInterface,
)
from vibey.domain.engine.services.interfaces.ledger_segment_interface import LedgerSegmentInterface
from vibey.domain.engine.services.interfaces.segment_hash_walk_interface import (
    SegmentHashWalkInterface,
)
from vibey.domain.engine.services.segment_hash_walk import SegmentHashWalk


class LedgerStorage(LedgerStorageInterface):
    # The largest `event.seq` PostgreSQL holds (bigint): "to the end of the ledger".
    LAST_SEQ = 2**63 - 1

    def __init__(
        self,
        *,
        ledger: LedgerRangeReaderInterface,
        segments: LedgerSegmentStoreInterface,
        archive: LedgerArchiveStoreInterface,
        verifier: SegmentDeepVerifierInterface,
        walk: SegmentHashWalkInterface | None = None,
    ) -> None:
        self._ledger = ledger
        self._segments = segments
        self._archive = archive
        self._verifier = verifier
        self._walk = walk or SegmentHashWalk()

    async def status(
        self, project_id: UUID, policy: LedgerRotationPolicyInterface, *, archive: bool
    ) -> LedgerTierStatus:
        held = await self._segments.segments_for_project(project_id)
        sealed_through = max((segment.last_seq for segment in held), default=0)
        tail = await self._tail(project_id, sealed_through)
        archived = None
        if archive:
            archived = await self._archive.archived_through(policy.archive_bucket, project_id)
        return LedgerTierStatus(
            standard_n=policy.standard_n,
            segment_records=policy.segment_records,
            codec=policy.codec,
            latest_seq=tail[-1].seq if tail else sealed_through,
            segments=len(held),
            sealed_through=sealed_through,
            plaintext_bytes=sum(s.manifest.plaintext_bytes for s in held if s.manifest),
            stored_bytes=sum(len(s.data) for s in held),
            archive_bucket=policy.archive_bucket,
            archived_through=archived,
        )

    async def archive(self, project_id: UUID, *, bucket: str) -> LedgerArchiveReport:
        held = await self._segments.segments_for_project(project_id)
        walked = self._walk.walk(project_id, held)
        if not walked.ok:
            # A chain that does not hold is never copied into the archive.
            through = await self._archive.archived_through(bucket, project_id)
            return LedgerArchiveReport(len(held), 0, through, walked.findings)
        written = await self._archive.put(bucket, project_id, held)
        contents = await self._archive.read(bucket, project_id)
        findings = contents.findings + self._walk.walk(project_id, contents.segments).findings
        return LedgerArchiveReport(len(held), written, contents.last_seq, findings)

    async def verify(
        self, project_id: UUID, *, bucket: str, archive: bool, deep: bool
    ) -> LedgerVerifyReport:
        held = await self._segments.segments_for_project(project_id)
        sealed_through = max((segment.last_seq for segment in held), default=0)
        tail = await self._tail(project_id, sealed_through)
        database = list(self._walk.walk(project_id, held, raw_tail=tail).findings)
        if deep:
            for segment in held:
                database.extend(await self._against_rows(project_id, segment))
        through: int | None = None
        archived: list[SegmentWalkFinding] = []
        if archive:
            through, archived = await self._verify_archive(project_id, bucket, held, deep=deep)
        return LedgerVerifyReport(
            deep=deep,
            segments=len(held),
            latest_seq=tail[-1].seq if tail else sealed_through,
            database_findings=tuple(database),
            archived_through=through,
            archive_findings=tuple(archived),
        )

    async def restore(self, project_id: UUID, *, bucket: str) -> LedgerRestoreResult:
        contents = await self._archive.read(bucket, project_id)
        findings = list(contents.findings)
        findings.extend(self._walk.walk(project_id, contents.segments).findings)
        events: list[LedgerEvent] = []
        for segment in contents.segments:
            decoded, found = self._verifier.verify(project_id, segment)
            events.extend(decoded)
            findings.extend(found)
        return LedgerRestoreResult(() if findings else tuple(events), tuple(findings))

    async def _tail(self, project_id: UUID, sealed_through: int) -> tuple[LedgerEvent, ...]:
        return await self._ledger.range(
            project_id, from_seq=sealed_through + 1, to_seq=self.LAST_SEQ
        )

    async def _against_rows(
        self, project_id: UUID, segment: LedgerSegmentInterface
    ) -> tuple[SegmentWalkFinding, ...]:
        decoded, findings = self._verifier.verify(project_id, segment)
        if findings:
            return findings
        rows = await self._ledger.range(
            project_id, from_seq=segment.first_seq, to_seq=segment.last_seq
        )
        if rows == decoded:
            return ()
        detail = "the segment's records differ from the ledger's rows"
        return (SegmentWalkFinding(SegmentWalkFindingKind.RECORDS, segment.first_seq, detail),)

    async def _verify_archive(
        self,
        project_id: UUID,
        bucket: str,
        held: Sequence[LedgerSegmentInterface],
        *,
        deep: bool,
    ) -> tuple[int, list[SegmentWalkFinding]]:
        contents = await self._archive.read(bucket, project_id)
        findings = list(contents.findings)
        findings.extend(self._walk.walk(project_id, contents.segments).findings)
        sealed = {segment.first_seq: segment for segment in held}
        for segment in contents.segments:
            own = sealed.get(segment.first_seq)
            if own is None or not segment.same_seal(own):
                detail = "the database holds no segment with this range and digest"
                findings.append(
                    SegmentWalkFinding(
                        SegmentWalkFindingKind.ARCHIVE_ENTRY, segment.first_seq, detail
                    )
                )
            if deep:
                findings.extend(self._verifier.verify(project_id, segment)[1])
        return contents.last_seq, findings
