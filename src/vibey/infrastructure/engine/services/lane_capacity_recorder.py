# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Writes a lane's capacity changes to the fleet ledger, where its measurements go."""

from __future__ import annotations

from vibey.application.engine.services.interfaces.clock_interface import ClockInterface
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.provenance import Provenance
from vibey.domain.engine.models.surface_name import SurfaceName
from vibey.domain.engine.services.delivery_correlation import DeliveryCorrelation
from vibey.domain.engine.services.ledger import Ledger
from vibey.infrastructure.engine.models.ledger_event_draft import LedgerEventDraft
from vibey.infrastructure.engine.repositories.interfaces.fleet_ledger_project_interface import (
    FleetLedgerProjectInterface,
)
from vibey.infrastructure.engine.repositories.interfaces.postgres_ledger_repository_interface import (
    PostgresLedgerRepositoryInterface,
)
from vibey.infrastructure.engine.services.interfaces.lane_capacity_recorder_interface import (
    LaneCapacityRecorderInterface,
)


class LaneCapacityRecorder(LaneCapacityRecorderInterface):
    def __init__(
        self,
        ledger: PostgresLedgerRepositoryInterface,
        fleet: FleetLedgerProjectInterface,
        *,
        clock: ClockInterface,
    ) -> None:
        self._ledger = ledger
        self._fleet = fleet
        self._clock = clock
        self._correlation = DeliveryCorrelation()

    async def record(
        self,
        surface: SurfaceName,
        *,
        before: int,
        after: int,
        p95_seconds: float | None,
        samples: int,
    ) -> None:
        payload: dict[str, object] = {
            "surface": surface.value,
            "from": before,
            "to": after,
            "p95_seconds": p95_seconds,
            "samples": samples,
        }
        project_id = await self._fleet.ensure()
        await self._ledger.append(
            LedgerEventDraft(
                project_id=project_id,
                cycle=1,
                phase=Phase.DONE,
                kind=EventKind.LANE_CAPACITY_CHANGED,
                engine_id=None,
                job_id=None,
                causation_id=None,
                correlation_id=self._correlation.for_project(project_id).value,
                # vibey measured it itself.
                provenance=Provenance.TRUSTED,
                produced_at=self._clock.now(),
                payload=payload,
                digest=Ledger.digest_event(payload),
            )
        )
