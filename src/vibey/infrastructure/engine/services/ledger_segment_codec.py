# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The `jsonl+zlib` ledger segment format (vibey#114).

A segment's plaintext is the ledger's own record lines, the one JSON object per event that
the handoff ledger and the published shard already carry, each followed by a newline, so
the three are one format. The plaintext is compressed with `ZlibCodec`. Another format is
another codec name; a reader refuses a name it does not know.

`open` returns rows shaped like `event` rows (ids as UUIDs, `produced_at` as an aware
datetime, the payload as JSON text, as the driver gives it), not events: the caller maps
them with the row mapper every reader of the ledger shares, so a value a newer vibey wrote
reads back as its `Unrecognized*` type exactly as it does from a raw row.
"""

from __future__ import annotations

import functools
import hashlib
import json
from collections.abc import Sequence
from datetime import datetime
from typing import Any
from uuid import UUID

from vibey.domain.engine.models.ledger_event import LedgerEvent
from vibey.domain.engine.models.segment_manifest import SegmentManifest
from vibey.domain.engine.services.interfaces.ledger_chain_interface import LedgerChainInterface
from vibey.domain.engine.services.interfaces.ledger_segment_interface import LedgerSegmentInterface
from vibey.domain.engine.services.ledger_chain import LedgerChain
from vibey.domain.engine.services.ledger_record import LedgerRecord
from vibey.domain.engine.services.ledger_segment import LedgerSegment
from vibey.infrastructure.engine.models.tier_record_error import TierRecordError
from vibey.infrastructure.engine.services.interfaces.compression_codec_interface import (
    CompressionCodecInterface,
)
from vibey.infrastructure.engine.services.interfaces.ledger_lines_interface import (
    LedgerLinesInterface,
)
from vibey.infrastructure.engine.services.interfaces.ledger_segment_codec_interface import (
    LedgerSegmentCodecInterface,
)
from vibey.infrastructure.engine.services.ledger_lines import LedgerLines
from vibey.infrastructure.engine.services.zlib_codec import ZlibCodec


class LedgerSegmentCodec(LedgerSegmentCodecInterface):
    """Seals and opens `jsonl+zlib` segments. Stateless."""

    JSONL_ZLIB = "jsonl+zlib"

    def __init__(
        self,
        *,
        lines: LedgerLinesInterface = LedgerLines.ledger_lines(),
        compression: CompressionCodecInterface = ZlibCodec.default_codec(),
        name: str = JSONL_ZLIB,
        chain: LedgerChainInterface | None = None,
    ) -> None:
        self._lines = lines
        self._compression = compression
        self._name = name
        self._chain = chain or LedgerChain()

    @property
    def name(self) -> str:
        return self._name

    def seal(
        self, project_id: UUID, events: Sequence[LedgerEvent], *, prev_link: str | None = None
    ) -> LedgerSegment:
        ordered = sorted(events, key=lambda event: event.seq)
        if not ordered:
            raise ValueError("a ledger segment holds at least one event")
        seqs = [event.seq for event in ordered]
        if any(event.project_id != project_id for event in ordered):
            raise ValueError(f"events {seqs} belong to another project than {project_id}")
        if seqs != list(range(seqs[0], seqs[-1] + 1)):
            raise ValueError(f"a ledger segment holds a contiguous run of seqs, not {seqs}")
        plaintext = "".join(self._lines.encode(event) + "\n" for event in ordered).encode("utf-8")
        return LedgerSegment.seal(
            project_id=project_id,
            first_seq=seqs[0],
            last_seq=seqs[-1],
            codec=self._name,
            data=self._compression.compress(plaintext),
            manifest=self._manifest(project_id, ordered, plaintext, prev_link),
        )

    def _manifest(
        self,
        project_id: UUID,
        ordered: Sequence[LedgerEvent],
        plaintext: bytes,
        prev_link: str | None,
    ) -> SegmentManifest | None:
        # A window that starts mid-history has no manifest unless the link before it is
        # given: a guessed one would be a claim nobody checked.
        if prev_link is None:
            if ordered[0].seq != 1:
                return None
            prev_link = self._chain.genesis(project_id)
        end_link = prev_link
        for event in ordered:
            end_link = self._chain.link(end_link, event)
        return SegmentManifest(
            plaintext_digest=hashlib.sha256(plaintext).hexdigest(),
            plaintext_bytes=len(plaintext),
            prev_link=prev_link,
            end_link=end_link,
            chain_scheme=self._chain.scheme,
            event_digests=tuple((event.seq, event.digest) for event in ordered),
        )

    def open(self, project_id: UUID, segment: LedgerSegmentInterface) -> tuple[dict[str, Any], ...]:
        where = f"{project_id}:{segment.first_seq}-{segment.last_seq}"
        if segment.codec != self._name:
            raise TierRecordError(
                f"ledger segment {where} uses codec {segment.codec!r}, "
                "which this reader does not know"
            )
        if segment.project_id != project_id or not segment.intact:
            raise TierRecordError(f"ledger segment {where} failed its digest or identity check")
        try:
            text = self._compression.decompress(segment.data).decode("utf-8")
            rows = tuple(
                self._row(json.loads(line, parse_constant=self._refuse_constant))
                for line in text.splitlines()
            )
        except Exception as exc:  # noqa: BLE001 - every codec reports corrupt bytes differently
            raise TierRecordError(f"invalid ledger segment {where}") from exc
        expected = list(range(segment.first_seq, segment.last_seq + 1))
        if [row["seq"] for row in rows] != expected or any(
            row["project_id"] != project_id for row in rows
        ):
            raise TierRecordError(f"ledger segment {where} identity mismatch")
        return rows

    @staticmethod
    def _row(fields: object) -> dict[str, Any]:
        if not isinstance(fields, dict) or fields.keys() != LedgerRecord.RECORD_FIELDS:
            raise ValueError("a segment line is not a ledger record")
        job_id, causation_id = fields["job_id"], fields["causation_id"]
        return {
            **fields,
            "event_id": UUID(fields["event_id"]),
            "project_id": UUID(fields["project_id"]),
            "job_id": None if job_id is None else UUID(job_id),
            "causation_id": None if causation_id is None else UUID(causation_id),
            "correlation_id": UUID(fields["correlation_id"]),
            "produced_at": datetime.fromisoformat(fields["produced_at"]),
            "payload": json.dumps(fields["payload"]),
        }

    @staticmethod
    def _refuse_constant(name: str) -> object:
        # PostgreSQL's jsonb cannot hold NaN, so a segment that does is corrupt.
        raise ValueError(f"{name} is not a JSON number")

    @classmethod
    @functools.cache
    def segment_codec(cls) -> LedgerSegmentCodec:
        return cls()
