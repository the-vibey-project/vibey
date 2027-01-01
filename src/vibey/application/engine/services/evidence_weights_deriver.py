# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Derives each engine's evidence factor from its measured runs, and ledgers each change.

8.g requires rotation weights chosen from live evidence and each derivation published with
that evidence. Only `ok` and `failed` runs are samples: a capacity rejection or a
cancellation says nothing about an engine's quality, and credits are not a rate limit.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import asdict
from statistics import median
from uuid import UUID

from vibey.application.engine.contracts.engine_event import EngineEvent
from vibey.application.engine.services.interfaces.build_ledger_interface import BuildLedgerInterface
from vibey.application.engine.services.interfaces.clock_interface import ClockInterface
from vibey.application.engine.services.interfaces.evidence_weights_deriver_interface import (
    EvidenceWeightsDeriverInterface,
)
from vibey.application.engine.services.interfaces.ledger_reader_interface import (
    LedgerReaderInterface,
)
from vibey.application.engine.services.interfaces.logger_interface import LoggerInterface
from vibey.domain.engine.models.engine_evidence import EngineEvidence
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.evidence_config import EvidenceConfig
from vibey.domain.engine.models.ledger_event import LedgerEvent
from vibey.domain.engine.models.malformed_measurement import MalformedMeasurement
from vibey.domain.engine.models.measured_outcome import MeasuredOutcome
from vibey.domain.engine.models.measurement import Measurement
from vibey.domain.engine.models.metric import Metric
from vibey.domain.engine.models.subject_kind import SubjectKind
from vibey.domain.engine.services.delivery_correlation import DeliveryCorrelation
from vibey.domain.engine.services.evidence_weighting import EvidenceWeighting
from vibey.domain.engine.services.interfaces.evidence_weighting_interface import (
    EvidenceWeightingInterface,
)
from vibey.domain.engine.services.measurement_codec import MeasurementCodec


class EvidenceWeightsDeriver(EvidenceWeightsDeriverInterface):
    def __init__(
        self,
        *,
        ledger: LedgerReaderInterface,
        recorder: BuildLedgerInterface,
        config: EvidenceConfig,
        clock: ClockInterface,
        logger: LoggerInterface,
        weighting: EvidenceWeightingInterface | None = None,
    ) -> None:
        self._ledger = ledger
        self._recorder = recorder
        self._config = config
        self._clock = clock
        self._logger = logger
        self._weighting = weighting or EvidenceWeighting(config.to_band())
        self._codec = MeasurementCodec()
        self._warned: set[UUID] = set()
        self._correlation = DeliveryCorrelation()

    async def factors(
        self, project_id: UUID, engines: Sequence[EngineId]
    ) -> Mapping[EngineId, float]:
        neutral = {engine: 1.0 for engine in engines}
        if not self._config.enabled:
            return neutral
        events = await self._ledger.all_for_project(project_id)
        samples = self._samples(events, engines)
        evidence = [self._evidence(engine, samples[engine]) for engine in neutral]
        derived = self._weighting.factors(evidence)
        published = {engine.value: factor for engine, factor in derived.items()}
        if published == self._last_published(events):
            return derived
        # The change is caused by the newest run it was derived from, and is recorded
        # against that run's job and cycle.
        caused_by = max(
            (event for kept in samples.values() for event, _ in kept if event.job_id is not None),
            key=lambda event: event.seq,
            default=None,
        )
        if caused_by is None or caused_by.job_id is None:
            # Unpublishable, so unapplied (8.g).
            return neutral
        await self._recorder.record(
            project_id=project_id,
            cycle=caused_by.cycle,
            job_id=caused_by.job_id,
            engine_id=None,
            correlation_id=self._correlation.for_project(project_id).value,
            causation_id=caused_by.event_id,
            event=EngineEvent(
                kind=EventKind.WEIGHTS_DERIVED.value,
                at=self._clock.now(),
                payload={
                    "factors": published,
                    "evidence": {
                        item.engine_id.value: {
                            "successes": item.successes,
                            "failures": item.failures,
                            "median_latency_s": item.median_latency_s,
                            "samples": item.samples,
                        }
                        for item in evidence
                    },
                    "band": asdict(self._config.to_band()),
                    "window": self._config.window,
                },
            ),
        )
        return derived

    def _samples(
        self, events: Sequence[LedgerEvent], engines: Sequence[EngineId]
    ) -> dict[EngineId, list[tuple[LedgerEvent, Measurement]]]:
        """Each engine's last `window` runs that succeeded or failed, in ledger order."""
        kept: dict[EngineId, list[tuple[LedgerEvent, Measurement]]] = {
            engine: [] for engine in engines
        }
        names = {engine.value: engine for engine in engines}
        for event in events:
            if event.kind is not EventKind.MEASUREMENT_RECORDED or not event.interpretable:
                continue
            try:
                measurement = self._codec.decode(event.payload)
            except MalformedMeasurement as error:
                self._warn_once(event, "evidence_weights.malformed", str(error))
                continue
            if lost := self._codec.unreadable(event.payload):
                self._warn_once(event, "evidence_weights.unreadable_readings", ", ".join(lost))
            subject = measurement.subject
            if subject.kind is not SubjectKind.LOOP or subject.name not in names:
                continue
            if measurement.outcome in (MeasuredOutcome.OK, MeasuredOutcome.FAILED):
                kept[names[subject.name]].append((event, measurement))
        return {engine: runs[-self._config.window :] for engine, runs in kept.items()}

    def _warn_once(self, event: LedgerEvent, name: str, error: str) -> None:
        """The ledger never changes, so a bad record would be reported on every derivation."""
        if event.event_id not in self._warned:
            self._warned.add(event.event_id)
            self._logger.warning(name, event_id=str(event.event_id), error=error)

    @staticmethod
    def _evidence(
        engine: EngineId, samples: Sequence[tuple[LedgerEvent, Measurement]]
    ) -> EngineEvidence:
        ok = [run for _, run in samples if run.outcome is MeasuredOutcome.OK]
        latencies = [
            reading.value
            for run in ok
            for reading in run.readings
            if reading.metric is Metric.LATENCY_SECONDS and reading.value > 0
        ]
        return EngineEvidence(
            engine_id=engine,
            successes=len(ok),
            failures=len(samples) - len(ok),
            median_latency_s=median(latencies) if latencies else None,
        )

    @staticmethod
    def _last_published(events: Sequence[LedgerEvent]) -> object:
        """The factors of the latest derivation on the ledger, or None before the first."""
        for event in reversed(events):
            if event.kind is EventKind.WEIGHTS_DERIVED:
                return event.payload.get("factors")
        return None
