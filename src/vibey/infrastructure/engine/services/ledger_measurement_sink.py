# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Measurements join the ledger (8.g, #647): in their own project's ledger when they carry a
scope, else in the fleet ledger project."""

from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.measurement import Measurement
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.provenance import Provenance
from vibey.domain.engine.models.subject_kind import SubjectKind
from vibey.domain.engine.services.delivery_correlation import DeliveryCorrelation
from vibey.domain.engine.services.engine import Engine
from vibey.domain.engine.services.interfaces.delivery_correlation_interface import (
    DeliveryCorrelationInterface,
)
from vibey.domain.engine.services.interfaces.measurement_codec_interface import (
    MeasurementCodecInterface,
)
from vibey.domain.engine.services.ledger import Ledger
from vibey.domain.engine.services.measurement_codec import MeasurementCodec
from vibey.infrastructure.engine.models.ledger_event_draft import LedgerEventDraft
from vibey.infrastructure.engine.repositories.interfaces.fleet_ledger_project_interface import (
    FleetLedgerProjectInterface,
)
from vibey.infrastructure.engine.repositories.interfaces.postgres_ledger_repository_interface import (
    PostgresLedgerRepositoryInterface,
)
from vibey.infrastructure.engine.services.interfaces.ledger_measurement_sink_interface import (
    LedgerMeasurementSinkInterface,
)


class LedgerMeasurementSink(LedgerMeasurementSinkInterface):
    def __init__(
        self,
        ledger: PostgresLedgerRepositoryInterface,
        fleet: FleetLedgerProjectInterface,
        *,
        codec: MeasurementCodecInterface = MeasurementCodec(),
        correlation: DeliveryCorrelationInterface = DeliveryCorrelation(),
    ) -> None:
        self._ledger = ledger
        self._fleet = fleet
        self._codec = codec
        self._correlation = correlation
        self._engines = Engine.engine_id_parser()

    async def record(self, measurement: Measurement) -> None:
        # Encoded first: a measurement the codec refuses appends nothing.
        payload = self._codec.encode(measurement)
        scope = measurement.scope
        if scope is None:
            project_id = await self._fleet.ensure()
            cycle, phase, job_id = 1, Phase.DONE, None
        else:
            project_id, cycle, phase, job_id = (
                scope.project_id,
                scope.cycle,
                scope.phase,
                scope.job_id,
            )
        subject = measurement.subject
        engine_id = self._engines.known(subject.name) if subject.kind is SubjectKind.LOOP else None
        await self._ledger.append(
            LedgerEventDraft(
                project_id=project_id,
                cycle=cycle,
                phase=phase,
                kind=EventKind.MEASUREMENT_RECORDED,
                engine_id=engine_id,
                job_id=job_id,
                causation_id=measurement.causation_id,
                correlation_id=self._correlation.for_project(project_id).value,
                # vibey measured it itself.
                provenance=Provenance.TRUSTED,
                produced_at=measurement.ended_at,
                payload=payload,
                digest=Ledger.digest_event(payload),
            )
        )
