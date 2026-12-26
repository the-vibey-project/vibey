# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Measurements join the ledger, in their project or in the fleet ledger (#647)."""

from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest

from tests.fakes.ledger_repository import InMemoryLedgerRepository
from tests.fakes.measurement import InMemoryFleetLedgerProject
from vibey.application.engine.services.interfaces.measurement_port_interface import (
    MeasurementPortInterface,
)
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.measured_outcome import MeasuredOutcome
from vibey.domain.engine.models.measured_subject import MeasuredSubject
from vibey.domain.engine.models.measurement import Measurement
from vibey.domain.engine.models.measurement_scope import MeasurementScope
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.provenance import Provenance
from vibey.domain.engine.models.subject_kind import SubjectKind
from vibey.domain.engine.models.unrecognized_measured_outcome import UnrecognizedMeasuredOutcome
from vibey.domain.engine.services.delivery_correlation import DeliveryCorrelation
from vibey.domain.engine.services.measurement_codec import MeasurementCodec
from vibey.infrastructure.engine.services.interfaces.ledger_measurement_sink_interface import (
    LedgerMeasurementSinkInterface,
)
from vibey.infrastructure.engine.services.ledger_measurement_sink import LedgerMeasurementSink

_STARTED = datetime(2026, 12, 1, 12, 0, tzinfo=UTC)
_FLEET = MeasurementScope.FLEET_PROJECT_ID


def _measurement(
    *,
    subject: MeasuredSubject | None = None,
    scope: MeasurementScope | None = None,
    outcome: MeasuredOutcome | UnrecognizedMeasuredOutcome = MeasuredOutcome.OK,
    causation_id: UUID | None = None,
) -> Measurement:
    return Measurement(
        measurement_id=uuid4(),
        subject=subject or MeasuredSubject(SubjectKind.LANE, "x"),
        outcome=outcome,
        started_at=_STARTED,
        ended_at=_STARTED + timedelta(seconds=2),
        causation_id=causation_id,
        scope=scope,
    )


def _sink() -> tuple[LedgerMeasurementSink, InMemoryLedgerRepository, InMemoryFleetLedgerProject]:
    ledger, fleet = InMemoryLedgerRepository(None), InMemoryFleetLedgerProject()
    return LedgerMeasurementSink(ledger, fleet), ledger, fleet


async def test_a_scoped_measurement_joins_its_projects_ledger() -> None:
    sink, ledger, fleet = _sink()
    scope = MeasurementScope(uuid4(), 3, Phase.BUILD, uuid4())
    measurement = _measurement(scope=scope, causation_id=uuid4())

    await sink.record(measurement)

    (event,) = ledger.events
    assert (event.project_id, event.cycle, event.phase, event.job_id) == (
        scope.project_id,
        3,
        Phase.BUILD,
        scope.job_id,
    )
    assert event.kind is EventKind.MEASUREMENT_RECORDED
    assert event.provenance is Provenance.TRUSTED
    assert event.causation_id == measurement.causation_id
    assert event.produced_at == measurement.ended_at
    assert event.correlation_id == DeliveryCorrelation().for_project(scope.project_id).value
    decoded = MeasurementCodec().decode(event.payload)
    assert decoded.measurement_id == measurement.measurement_id
    assert decoded.subject == measurement.subject
    assert fleet.ensures == 0


async def test_an_unscoped_measurement_joins_the_fleet_ledger() -> None:
    sink, ledger, fleet = _sink()

    await sink.record(_measurement())

    (event,) = ledger.events
    assert (event.project_id, event.cycle, event.phase, event.job_id) == (
        _FLEET,
        1,
        Phase.DONE,
        None,
    )
    assert fleet.ensures == 1


@pytest.mark.parametrize(
    ("kind", "name", "engine_id"),
    [
        (SubjectKind.LOOP, "claudeloop", EngineId.CLAUDELOOP),
        (SubjectKind.LOOP, "nobody-loop", None),
        (SubjectKind.LANE, "claudeloop", None),
    ],
)
async def test_a_loop_subject_names_its_engine_and_nothing_else_does(
    kind: SubjectKind, name: str, engine_id: EngineId | None
) -> None:
    sink, ledger, _ = _sink()

    await sink.record(_measurement(subject=MeasuredSubject(kind, name)))

    assert ledger.events[0].engine_id == engine_id


async def test_a_refused_measurement_appends_nothing() -> None:
    sink, ledger, fleet = _sink()

    with pytest.raises(ValueError):
        await sink.record(_measurement(outcome=UnrecognizedMeasuredOutcome("warped")))

    assert ledger.events == ()
    assert fleet.ensures == 0


async def test_a_ledger_failure_reaches_the_caller() -> None:
    sink, ledger, _ = _sink()
    ledger.fail_next_append(RuntimeError("ledger down"))

    with pytest.raises(RuntimeError, match="ledger down"):
        await sink.record(_measurement())


async def test_a_fleet_failure_reaches_the_caller() -> None:
    sink, ledger, fleet = _sink()
    fleet.fail_next(RuntimeError("fleet down"))

    with pytest.raises(RuntimeError, match="fleet down"):
        await sink.record(_measurement())

    assert ledger.events == ()


def test_the_sink_satisfies_its_interfaces() -> None:
    sink, _, _ = _sink()

    assert isinstance(sink, LedgerMeasurementSinkInterface)
    assert isinstance(sink, MeasurementPortInterface)
