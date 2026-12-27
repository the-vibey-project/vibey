# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The `ledger.rotate` job: seal one window of a ledger and record what it cost (vibey#114).

Stage one of ADR-0123: copy first. The raw rows stay, so a replay seals the same bytes
(a no-op) and records the seal only if the ledger does not already hold it.
"""

from __future__ import annotations

from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.models.failure import Failure
from vibey.application.engine.models.queue import Queue
from vibey.application.engine.models.success import Success
from vibey.application.engine.services.interfaces.clock_interface import ClockInterface
from vibey.application.engine.services.interfaces.job_handler_interface import JobHandlerInterface
from vibey.application.engine.services.interfaces.ledger_rotate_handler_interface import (
    LedgerRotateHandlerInterface,
)
from vibey.application.engine.services.interfaces.ledger_rotation_record_interface import (
    LedgerRotationRecordInterface,
)
from vibey.application.engine.services.interfaces.ledger_sealer_interface import (
    LedgerSealerInterface,
)
from vibey.domain.engine.models.failure_class import FailureClass
from vibey.domain.engine.services.ledger_rotation_policy import LedgerRotationPolicy


class LedgerRotateHandler(LedgerRotateHandlerInterface, JobHandlerInterface):
    def __init__(
        self,
        *,
        sealer: LedgerSealerInterface,
        record: LedgerRotationRecordInterface,
        clock: ClockInterface,
    ) -> None:
        self._sealer = sealer
        self._record = record
        self._clock = clock

    async def handle(self, job: JobRecord) -> Queue.Outcome:
        codec = job.payload.get("codec")
        if codec != LedgerRotationPolicy.CODEC:
            return Failure(FailureClass.VIBEY, f"this vibey does not write codec {codec!r}")
        first_seq = int(str(job.payload["first_seq"]))
        last_seq = int(str(job.payload["last_seq"]))
        started = self._clock.now()
        segment = await self._sealer.seal(job.project_id, first_seq=first_seq, last_seq=last_seq)
        manifest = segment.manifest
        if manifest is None:
            return Failure(FailureClass.VIBEY, f"segment {first_seq}-{last_seq} has no manifest")
        if not await self._record.sealed_recorded(job.project_id, segment.digest):
            elapsed = self._clock.now() - started
            await self._record.record_sealed(
                job,
                {
                    "first_seq": first_seq,
                    "last_seq": last_seq,
                    "codec": segment.codec,
                    "segment_digest": segment.digest,
                    "records": segment.record_count,
                    "bytes_in": manifest.plaintext_bytes,
                    "bytes_out": len(segment.data),
                    "ratio": round(manifest.plaintext_bytes / len(segment.data), 4),
                    "duration_ms": round(elapsed.total_seconds() * 1000),
                },
            )
        return Success({"segment_digest": segment.digest})
