# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The ledger's archive tier on the blob surface (vibey#114).

The blob port only puts and gets, so the archive needs no listing. Under one bucket, per
project:

- `<project>/data/<digest>`: a segment's stored bytes, addressed by their SHA-256;
- `<project>/segments/<first_seq, 20 digits>.json`: its range, codec, digest and manifest.
  Segments are contiguous from seq 1, so a reader walks from 1 to `last_seq + 1` until an
  entry is missing;
- `<project>/head.json`: how far the entries reach, so a lost entry is not mistaken for
  the end. It advances only after the entries are written and read back.

Data and entries are written once and never replaced.
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from typing import Any
from uuid import UUID

from vibey.application.engine.models.ledger_archive_contents import LedgerArchiveContents
from vibey.application.engine.services.interfaces.blob_port_interface import BlobPortInterface
from vibey.application.engine.services.interfaces.ledger_archive_store_interface import (
    LedgerArchiveStoreInterface,
)
from vibey.domain.engine.models.ledger_archive_error import LedgerArchiveError
from vibey.domain.engine.models.segment_manifest import SegmentManifest
from vibey.domain.engine.models.segment_walk_finding import SegmentWalkFinding
from vibey.domain.engine.models.segment_walk_finding_kind import SegmentWalkFindingKind
from vibey.domain.engine.services.interfaces.ledger_segment_interface import LedgerSegmentInterface
from vibey.domain.engine.services.ledger_segment import LedgerSegment
from vibey.infrastructure.engine.repositories.interfaces.blob_ledger_archive_interface import (
    BlobLedgerArchiveInterface,
)


class BlobLedgerArchive(BlobLedgerArchiveInterface, LedgerArchiveStoreInterface):
    FORMAT = "vibey-ledger-archive/1"
    JSON = "application/json"

    def __init__(self, blob: BlobPortInterface) -> None:
        self._blob = blob

    async def put(
        self, bucket: str, project_id: UUID, segments: Sequence[LedgerSegmentInterface]
    ) -> int:
        written = 0
        for segment in segments:
            await self._write_once(
                bucket, f"{project_id}/data/{segment.digest}", segment.data, None
            )
            written += await self._write_once(
                bucket,
                self._entry_key(project_id, segment.first_seq),
                self._encode(self._entry(segment)),
                self.JSON,
            )
        if segments and segments[-1].last_seq > await self.archived_through(bucket, project_id):
            await self._write(
                bucket,
                self._head_key(project_id),
                self._encode({"format": self.FORMAT, "last_seq": segments[-1].last_seq}),
                self.JSON,
            )
        return written

    async def read(self, bucket: str, project_id: UUID) -> LedgerArchiveContents:
        segments: list[LedgerSegmentInterface] = []
        next_seq = 1
        try:
            while (entry := await self._get(bucket, self._entry_key(project_id, next_seq))) is not (
                None
            ):
                segment = await self._segment(bucket, project_id, next_seq, entry)
                segments.append(segment)
                next_seq = segment.last_seq + 1
            head = await self.archived_through(bucket, project_id)
        except LedgerArchiveError as exc:
            return LedgerArchiveContents(tuple(segments), (self._finding(next_seq, str(exc)),))
        findings: tuple[SegmentWalkFinding, ...] = ()
        if next_seq <= head:
            detail = f"the head names seq {head} but the entries stop at {next_seq - 1}"
            findings = (self._finding(next_seq, detail),)
        return LedgerArchiveContents(tuple(segments), findings)

    async def archived_through(self, bucket: str, project_id: UUID) -> int:
        raw = await self._get(bucket, self._head_key(project_id))
        if raw is None:
            return 0
        try:
            return int(json.loads(raw)["last_seq"])
        except (ValueError, KeyError, TypeError) as exc:
            raise LedgerArchiveError(f"the archive head of {project_id} is unreadable") from exc

    async def _segment(
        self, bucket: str, project_id: UUID, first_seq: int, raw: bytes
    ) -> LedgerSegment:
        where = f"the archive entry of {project_id} at seq {first_seq}"
        try:
            fields = json.loads(raw)
            if (fields["format"], fields["project_id"], fields["first_seq"]) != (
                self.FORMAT,
                str(project_id),
                first_seq,
            ):
                raise ValueError("another format, project or seq")
            digest = str(fields["digest"])
            manifest = self._manifest(fields["manifest"])
            last_seq, codec = int(fields["last_seq"]), str(fields["codec"])
        except (ValueError, KeyError, TypeError) as exc:
            raise LedgerArchiveError(f"{where} is unreadable") from exc
        data = await self._get(bucket, f"{project_id}/data/{digest}")
        if data is None:
            raise LedgerArchiveError(f"{where} names data that is not stored")
        try:
            return LedgerSegment(
                project_id=project_id,
                first_seq=first_seq,
                last_seq=last_seq,
                codec=codec,
                digest=digest,
                data=data,
                manifest=manifest,
            )
        except ValueError as exc:
            raise LedgerArchiveError(f"{where} is unreadable") from exc

    async def _write_once(
        self, bucket: str, key: str, content: bytes, content_type: str | None
    ) -> int:
        """1 when written, 0 when the object already holds exactly these bytes."""
        held = await self._get(bucket, key)
        if held is None:
            await self._write(bucket, key, content, content_type)
            return 1
        if held != content:
            raise LedgerArchiveError(
                f"archive object {bucket}/{key} holds other bytes; it is never replaced"
            )
        return 0

    async def _write(self, bucket: str, key: str, content: bytes, content_type: str | None) -> None:
        await self._blob.put_blob(bucket, key, content, content_type)
        if await self._get(bucket, key) != content:
            raise LedgerArchiveError(f"archive object {bucket}/{key} did not read back as written")

    async def _get(self, bucket: str, key: str) -> bytes | None:
        try:
            return await self._blob.get_blob(bucket, key)
        except FileNotFoundError:
            return None

    def _entry(self, segment: LedgerSegmentInterface) -> dict[str, Any]:
        manifest = segment.manifest
        return {
            "format": self.FORMAT,
            "project_id": str(segment.project_id),
            "first_seq": segment.first_seq,
            "last_seq": segment.last_seq,
            "codec": segment.codec,
            "digest": segment.digest,
            "manifest": None
            if manifest is None
            else {
                "plaintext_digest": manifest.plaintext_digest,
                "plaintext_bytes": manifest.plaintext_bytes,
                "prev_link": manifest.prev_link,
                "end_link": manifest.end_link,
                "chain_scheme": manifest.chain_scheme,
                "event_digests": [list(pair) for pair in manifest.event_digests],
            },
        }

    @staticmethod
    def _manifest(fields: Any) -> SegmentManifest | None:
        if fields is None:
            return None
        return SegmentManifest(
            plaintext_digest=fields["plaintext_digest"],
            plaintext_bytes=int(fields["plaintext_bytes"]),
            prev_link=fields["prev_link"],
            end_link=fields["end_link"],
            chain_scheme=fields["chain_scheme"],
            event_digests=tuple((seq, digest) for seq, digest in fields["event_digests"]),
        )

    @staticmethod
    def _encode(fields: dict[str, Any]) -> bytes:
        return json.dumps(fields, sort_keys=True, separators=(",", ":")).encode("utf-8")

    @staticmethod
    def _entry_key(project_id: UUID, first_seq: int) -> str:
        return f"{project_id}/segments/{first_seq:020d}.json"

    @staticmethod
    def _head_key(project_id: UUID) -> str:
        return f"{project_id}/head.json"

    @staticmethod
    def _finding(seq: int, detail: str) -> SegmentWalkFinding:
        return SegmentWalkFinding(SegmentWalkFindingKind.ARCHIVE_ENTRY, seq, detail)
