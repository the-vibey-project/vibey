# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The one loop that samples every measurement source (8.g, #657): queue depth, a surface's
call window and a model's resident memory are not events anyone emits."""

from __future__ import annotations

import asyncio
from collections.abc import Callable, Sequence
from uuid import UUID, uuid4

from vibey.application.engine.services.interfaces.clock_interface import ClockInterface
from vibey.application.engine.services.interfaces.logger_interface import LoggerInterface
from vibey.application.engine.services.interfaces.measurement_port_interface import (
    MeasurementPortInterface,
)
from vibey.application.engine.services.interfaces.measurement_source_interface import (
    MeasurementSourceInterface,
)
from vibey.application.engine.services.interfaces.measurement_ticker_interface import (
    MeasurementTickerInterface,
)
from vibey.domain.engine.models.measured_outcome import MeasuredOutcome
from vibey.domain.engine.models.measured_subject import MeasuredSubject
from vibey.domain.engine.models.measurement import Measurement
from vibey.domain.engine.models.subject_kind import SubjectKind


class MeasurementTicker(MeasurementTickerInterface):
    def __init__(
        self,
        sources: Sequence[MeasurementSourceInterface],
        measurements: MeasurementPortInterface,
        *,
        clock: ClockInterface,
        interval_seconds: float,
        logger: LoggerInterface,
        instance: str = "",
        ids: Callable[[], UUID] = uuid4,
    ) -> None:
        if interval_seconds <= 0:
            raise ValueError("a measurement period must be positive")
        self._sources = tuple(sources)
        self._measurements = measurements
        self._clock = clock
        self._interval_seconds = interval_seconds
        self._logger = logger
        self._instance = instance
        self._ids = ids

    async def tick(self) -> int:
        """Record what every source collects; a source that fails is recorded as failed."""
        recorded = 0
        for source in self._sources:
            # Not MeasurementSampling: it cannot tell a broken source, which is recorded,
            # from a broken sink, which must reach the caller.
            try:
                batch = await source.collect()
            except Exception as exc:  # one broken source is recorded, and never silences the others
                batch = (self._failed(source, exc),)
            for measurement in batch:
                await self._measurements.record(measurement)
                recorded += 1
        return recorded

    async def run(self, stop: asyncio.Event) -> None:
        while not stop.is_set():
            try:
                await self.tick()
            except Exception as exc:  # a sink that is down now may be up next period
                self._logger.error("measurement tick failed", error=f"{type(exc).__name__}: {exc}")
            try:
                await asyncio.wait_for(stop.wait(), timeout=self._interval_seconds)
            except TimeoutError:
                continue

    def _failed(self, source: MeasurementSourceInterface, exc: Exception) -> Measurement:
        now = self._clock.now()
        return Measurement(
            measurement_id=self._ids(),
            subject=MeasuredSubject(SubjectKind.LANE, f"measure-source:{source.name}"),
            outcome=MeasuredOutcome.FAILED,
            started_at=now,
            ended_at=now,
            instance=self._instance,
            detail=f"{type(exc).__name__}: {exc}"[: Measurement.MAX_DETAIL_CHARS],
        )
