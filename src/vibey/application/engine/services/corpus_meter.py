# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from typing import TYPE_CHECKING
from uuid import uuid4

from vibey.application.engine.services.interfaces.corpus_meter_interface import (
    CorpusMeterInterface,
)
from vibey.domain.engine.models.measured_outcome import MeasuredOutcome
from vibey.domain.engine.models.measured_subject import MeasuredSubject
from vibey.domain.engine.models.measurement import Measurement
from vibey.domain.engine.models.metric import Metric
from vibey.domain.engine.models.reading import Reading
from vibey.domain.engine.models.subject_kind import SubjectKind

if TYPE_CHECKING:
    from datetime import datetime

    from vibey.application.engine.services.interfaces.clock_interface import ClockInterface
    from vibey.application.engine.services.interfaces.measurement_port_interface import (
        MeasurementPortInterface,
    )


class CorpusMeter(CorpusMeterInterface):
    """Corpus size, refresh duration and packet latency as measurements (8.g, #1611).

    They carry no scope, so the ledger sink files them in the fleet ledger, and they are
    published as every `MeasurementRecorded` is. The subject is `<corpus>:<operation>`.
    """

    def __init__(self, measurements: MeasurementPortInterface, clock: ClockInterface) -> None:
        self._measurements = measurements
        self._clock = clock

    def now(self) -> datetime:
        return self._clock.now()

    async def record(
        self,
        corpus: str,
        operation: str,
        outcome: MeasuredOutcome,
        started_at: datetime,
        *,
        size_bytes: int | None = None,
    ) -> None:
        ended_at = self._clock.now()
        readings = [Reading(Metric.LATENCY_SECONDS, (ended_at - started_at).total_seconds())]
        if size_bytes is not None:
            readings.append(Reading(Metric.SIZE_BYTES, size_bytes))
        await self._measurements.record(
            Measurement(
                measurement_id=uuid4(),
                subject=MeasuredSubject(SubjectKind.CORPUS, f"{corpus}:{operation}"),
                outcome=outcome,
                started_at=started_at,
                ended_at=ended_at,
                readings=tuple(readings),
            )
        )

    async def packet[T](self, corpus: str, compile_packet: Callable[[], Awaitable[T]]) -> T:
        started_at = self._clock.now()
        outcome = MeasuredOutcome.FAILED
        try:
            compiled = await compile_packet()
            outcome = MeasuredOutcome.OK
            return compiled
        except asyncio.CancelledError:
            outcome = MeasuredOutcome.CANCELLED
            raise
        finally:
            await self.record(corpus, "packet", outcome, started_at)
