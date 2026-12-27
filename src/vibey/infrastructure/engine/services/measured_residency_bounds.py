# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Residency bounds from the fleet ledger's MODEL measurements; each change is ledgered.

The loop service has no job, so this appends to the fleet ledger project directly, as
`LaneCapacityRecorder` does.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import asdict

from vibey.application.engine.services.interfaces.clock_interface import ClockInterface
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.ledger_event import LedgerEvent
from vibey.domain.engine.models.malformed_measurement import MalformedMeasurement
from vibey.domain.engine.models.measured_outcome import MeasuredOutcome
from vibey.domain.engine.models.metric import Metric
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.provenance import Provenance
from vibey.domain.engine.models.residency_bounds import ResidencyBounds
from vibey.domain.engine.models.subject_kind import SubjectKind
from vibey.domain.engine.services.delivery_correlation import DeliveryCorrelation
from vibey.domain.engine.services.interfaces.residency_tuning_interface import (
    ResidencyTuningInterface,
)
from vibey.domain.engine.services.ledger import Ledger
from vibey.domain.engine.services.measurement_codec import MeasurementCodec
from vibey.domain.engine.services.residency_tuning import ResidencyTuning
from vibey.infrastructure.engine.models.ledger_event_draft import LedgerEventDraft
from vibey.infrastructure.engine.repositories.interfaces.fleet_ledger_project_interface import (
    FleetLedgerProjectInterface,
)
from vibey.infrastructure.engine.repositories.interfaces.postgres_ledger_repository_interface import (
    PostgresLedgerRepositoryInterface,
)
from vibey.infrastructure.engine.services.interfaces.measured_residency_bounds_interface import (
    MeasuredResidencyBoundsInterface,
)


class MeasuredResidencyBounds(MeasuredResidencyBoundsInterface):
    def __init__(
        self,
        *,
        ledger: PostgresLedgerRepositoryInterface,
        fleet: FleetLedgerProjectInterface,
        clock: ClockInterface,
        tuning: ResidencyTuningInterface = ResidencyTuning.residency_tuning(),
    ) -> None:
        self._ledger = ledger
        self._fleet = fleet
        self._clock = clock
        self._tuning = tuning
        self._codec = MeasurementCodec()
        self._correlation = DeliveryCorrelation()

    async def bounds(self, model: str, defaults: ResidencyBounds) -> ResidencyBounds:
        project_id = await self._fleet.ensure()
        events = await self._ledger.all_for_project(project_id)
        loads, runs = self._samples(events, model)
        bounds = self._tuning.bounds(load_seconds=loads, run_seconds=runs, defaults=defaults)
        published = asdict(bounds)
        # Compared with the ledger, not with memory, so a restart repeats nothing.
        if published == self._last_published(events, model, asdict(defaults)):
            return bounds
        payload: dict[str, object] = {
            "model": model,
            "bounds": published,
            "defaults": asdict(defaults),
            "samples": {"load": len(loads), "run": len(runs)},
        }
        await self._ledger.append(
            LedgerEventDraft(
                project_id=project_id,
                cycle=1,
                phase=Phase.DONE,
                kind=EventKind.RESIDENCY_TUNED,
                engine_id=None,
                job_id=None,
                causation_id=None,
                correlation_id=self._correlation.for_project(project_id).value,
                provenance=Provenance.TRUSTED,
                produced_at=self._clock.now(),
                payload=payload,
                digest=Ledger.digest_event(payload),
            )
        )
        return bounds

    def _samples(
        self, events: Sequence[LedgerEvent], model: str
    ) -> tuple[list[float], list[float]]:
        loads: list[float] = []
        runs: list[float] = []
        for event in events:
            if event.kind is not EventKind.MEASUREMENT_RECORDED or not event.interpretable:
                continue
            try:
                measurement = self._codec.decode(event.payload)
            except MalformedMeasurement:
                continue
            subject = measurement.subject
            if subject.kind is not SubjectKind.MODEL or subject.name != model:
                continue
            if measurement.outcome is not MeasuredOutcome.OK:
                continue
            for reading in measurement.readings:
                if reading.metric is Metric.LOAD_SECONDS:
                    loads.append(reading.value)
                elif reading.metric is Metric.LATENCY_SECONDS:
                    runs.append(reading.value)
        return loads, runs

    @staticmethod
    def _last_published(events: Sequence[LedgerEvent], model: str, defaults: object) -> object:
        for event in reversed(events):
            if event.kind is EventKind.RESIDENCY_TUNED and event.payload.get("model") == model:
                return event.payload.get("bounds")
        return defaults
