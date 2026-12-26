# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A measurement log is forwarded into the ledger, once each, from a verified cursor
(8.g, 7.c, #650). Delivery commands and database-less processes write the log; this moves
its records through the process's measurement port."""

from __future__ import annotations

import asyncio
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Final, cast
from uuid import UUID, uuid4

from vibey.application.engine.services.interfaces.clock_interface import ClockInterface
from vibey.application.engine.services.interfaces.measurement_port_interface import (
    MeasurementPortInterface,
)
from vibey.domain.engine.models.malformed_measurement import MalformedMeasurement
from vibey.domain.engine.models.measured_outcome import MeasuredOutcome
from vibey.domain.engine.models.measured_subject import MeasuredSubject
from vibey.domain.engine.models.measurement import Measurement
from vibey.domain.engine.models.subject_kind import SubjectKind
from vibey.domain.engine.services.interfaces.measurement_codec_interface import (
    MeasurementCodecInterface,
)
from vibey.domain.engine.services.measurement_codec import MeasurementCodec
from vibey.infrastructure.engine.models.ingest_report import IngestReport
from vibey.infrastructure.engine.repositories.file_ingest_cursor import FileIngestCursor
from vibey.infrastructure.engine.repositories.interfaces.file_ingest_cursor_interface import (
    FileIngestCursorInterface,
)
from vibey.infrastructure.engine.services.interfaces.measurement_log_ingester_interface import (
    MeasurementLogIngesterInterface,
)
from vibey.infrastructure.gh.repositories.interfaces.measurement_log_interface import (
    MeasurementLogInterface,
)
from vibey.infrastructure.gh.repositories.measurement_log import MeasurementLog


class MeasurementLogIngester(MeasurementLogIngesterInterface):
    SUBJECT: Final = "vibey.measure.ingest"

    def __init__(
        self,
        measurements: MeasurementPortInterface,
        *,
        clock: ClockInterface,
        log: MeasurementLogInterface | None = None,
        cursor: FileIngestCursorInterface | None = None,
        codec: MeasurementCodecInterface | None = None,
        ids: Callable[[], UUID] = uuid4,
    ) -> None:
        self._measurements = measurements
        self._clock = clock
        self._log = log if log is not None else MeasurementLog()
        self._cursor = cursor if cursor is not None else FileIngestCursor()
        self._codec = codec if codec is not None else MeasurementCodec()
        self._ids = ids

    async def ingest(self, path: Path) -> IngestReport:
        """At least once: the cursor moves only after a record is durably kept, and the
        ledger absorbs a replayed measurement by its id."""
        records = await asyncio.to_thread(self._log.read, path)
        position = self._cursor.load(path)
        done = 0
        if position is not None:
            done, digest = position
            if done > len(records) or records[done - 1]["digest"] != digest:
                raise ValueError(
                    f"measurement log {path} no longer matches its ingest cursor at seq "
                    f"{done}; it was rewritten or replaced"
                )
        malformed: list[str] = []
        for seq, record in enumerate(records[done:], start=done + 1):
            try:
                measurement = self._codec.decode(cast("Mapping[str, object]", record["payload"]))
            except MalformedMeasurement as exc:
                measurement = self._unreadable(f"{path.name} seq {seq}: {exc}"[:500])
                malformed.append(measurement.detail)
            await self._measurements.record(measurement)
            self._cursor.save(path, seq, str(record["digest"]))
        return IngestReport(
            read=len(records),
            recorded=len(records) - done,
            skipped=done,
            malformed=tuple(malformed),
        )

    def _unreadable(self, detail: str) -> Measurement:
        """A record nothing can read is itself measured, so it is never silently dropped."""
        now = self._clock.now()
        return Measurement(
            measurement_id=self._ids(),
            subject=MeasuredSubject(SubjectKind.LANE, self.SUBJECT),
            outcome=MeasuredOutcome.FAILED,
            started_at=now,
            ended_at=now,
            detail=detail,
        )
