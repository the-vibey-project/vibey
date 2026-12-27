# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Residency bounds follow measured load times, and each change is ledgered once (#705)."""

from datetime import UTC, datetime, timedelta
from uuid import uuid4

from tests.fakes.ledger_repository import InMemoryLedgerRepository
from tests.fakes.loops import FakeMeasuredResidencyBounds
from tests.fakes.measurement import InMemoryFleetLedgerProject
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.measured_outcome import MeasuredOutcome
from vibey.domain.engine.models.measured_subject import MeasuredSubject
from vibey.domain.engine.models.measurement import Measurement
from vibey.domain.engine.models.metric import Metric
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.provenance import Provenance
from vibey.domain.engine.models.reading import Reading
from vibey.domain.engine.models.residency_bounds import ResidencyBounds
from vibey.domain.engine.models.subject_kind import SubjectKind
from vibey.domain.engine.services.ledger import Ledger
from vibey.infrastructure.engine.models.ledger_event_draft import LedgerEventDraft
from vibey.infrastructure.engine.services.interfaces.measured_residency_bounds_interface import (
    MeasuredResidencyBoundsInterface,
)
from vibey.infrastructure.engine.services.ledger_measurement_sink import LedgerMeasurementSink
from vibey.infrastructure.engine.services.measured_residency_bounds import (
    MeasuredResidencyBounds,
)

NOW = datetime(2026, 9, 22, 12, 0, tzinfo=UTC)
MODEL = "gpt-oss:20b"
DEFAULTS = ResidencyBounds(max_wait_seconds=900.0, min_hold_runs=1)
TUNED = ResidencyBounds(max_wait_seconds=600.0, min_hold_runs=3)


class _Clock:
    def now(self) -> datetime:
        return NOW


def _rig() -> tuple[MeasuredResidencyBounds, InMemoryLedgerRepository, InMemoryFleetLedgerProject]:
    ledger, fleet = InMemoryLedgerRepository(projects=None), InMemoryFleetLedgerProject()
    return MeasuredResidencyBounds(ledger=ledger, fleet=fleet, clock=_Clock()), ledger, fleet


async def _measure(
    ledger: InMemoryLedgerRepository,
    fleet: InMemoryFleetLedgerProject,
    *,
    name: str = MODEL,
    outcome: MeasuredOutcome = MeasuredOutcome.OK,
) -> None:
    sink = LedgerMeasurementSink(ledger, fleet)
    for _ in range(5):
        await sink.record(
            Measurement(
                measurement_id=uuid4(),
                subject=MeasuredSubject(kind=SubjectKind.MODEL, name=name),
                outcome=outcome,
                started_at=NOW - timedelta(seconds=40),
                ended_at=NOW,
                readings=(
                    Reading(metric=Metric.LOAD_SECONDS, value=30.0),
                    Reading(metric=Metric.LATENCY_SECONDS, value=10.0),
                    Reading(metric=Metric.COUNT, value=1.0),
                ),
            )
        )


async def _tunings(
    ledger: InMemoryLedgerRepository, fleet: InMemoryFleetLedgerProject
) -> list[object]:
    events = await ledger.all_for_project(fleet.project_id)
    return [event.payload for event in events if event.kind is EventKind.RESIDENCY_TUNED]


async def test_without_measurements_the_configured_bounds_hold() -> None:
    subject, ledger, fleet = _rig()
    await _measure(ledger, fleet, name="another:model")
    await _measure(ledger, fleet, outcome=MeasuredOutcome.FAILED)

    assert await subject.bounds(MODEL, DEFAULTS) == DEFAULTS
    assert await _tunings(ledger, fleet) == []


async def test_measured_bounds_replace_the_defaults_and_are_ledgered_once() -> None:
    subject, ledger, fleet = _rig()
    await _measure(ledger, fleet)

    assert await subject.bounds(MODEL, DEFAULTS) == TUNED
    assert await subject.bounds(MODEL, DEFAULTS) == TUNED

    assert await _tunings(ledger, fleet) == [
        {
            "model": MODEL,
            "bounds": {"max_wait_seconds": 600.0, "min_hold_runs": 3},
            "defaults": {"max_wait_seconds": 900.0, "min_hold_runs": 1},
            "samples": {"load": 5, "run": 5},
        }
    ]


async def test_the_fake_satisfies_the_interface() -> None:
    fake = FakeMeasuredResidencyBounds()
    assert isinstance(fake, MeasuredResidencyBoundsInterface)
    assert await fake.bounds(MODEL, DEFAULTS) == DEFAULTS
    fake.tuned = TUNED
    assert await fake.bounds(MODEL, DEFAULTS) == TUNED
    assert fake.asked == [MODEL, MODEL]


async def test_a_malformed_measurement_is_passed_over() -> None:
    subject, ledger, fleet = _rig()
    payload: dict[str, object] = {"nonsense": True}
    await ledger.append(
        LedgerEventDraft(
            project_id=fleet.project_id,
            cycle=1,
            phase=Phase.DONE,
            kind=EventKind.MEASUREMENT_RECORDED,
            engine_id=None,
            job_id=None,
            causation_id=None,
            correlation_id=uuid4(),
            provenance=Provenance.TRUSTED,
            produced_at=NOW,
            payload=payload,
            digest=Ledger.digest_event(payload),
        )
    )

    assert await subject.bounds(MODEL, DEFAULTS) == DEFAULTS
