# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Appends `EternityBackedOff` to the project's ledger (#1178, 7.c).

Append-only, trusted provenance. A ledger that cannot be written is logged and the worker
carries on: the back-off itself has already happened.
"""

from __future__ import annotations

from uuid import UUID

from vibey.application.engine.services.interfaces.clock_interface import ClockInterface
from vibey.application.engine.services.interfaces.logger_interface import LoggerInterface
from vibey.application.engine.services.interfaces.project_repository_interface import (
    ProjectRepositoryInterface,
)
from vibey.domain.engine.models.eternity_hold import EternityHold
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.provenance import Provenance
from vibey.domain.engine.services.delivery_correlation import DeliveryCorrelation
from vibey.domain.engine.services.ledger import Ledger
from vibey.infrastructure.engine.models.ledger_event_draft import LedgerEventDraft
from vibey.infrastructure.engine.repositories.interfaces.postgres_ledger_repository_interface import (
    PostgresLedgerRepositoryInterface,
)
from vibey.infrastructure.engine.services.interfaces.eternity_ledger_recorder_interface import (
    EternityLedgerRecorderInterface,
)


class EternityLedgerRecorder(EternityLedgerRecorderInterface):
    def __init__(
        self,
        *,
        ledger: PostgresLedgerRepositoryInterface,
        projects: ProjectRepositoryInterface,
        clock: ClockInterface,
        logger: LoggerInterface,
    ) -> None:
        self._ledger = ledger
        self._projects = projects
        self._clock = clock
        self._log = logger

    async def backed_off(self, project_id: UUID, hold: EternityHold, *, owner: str) -> None:
        try:
            project = await self._projects.get(project_id)
            if project is None or not isinstance(project.phase, Phase):
                self._log.warning("eternity.unledgered", reason="unknown project or phase")
                return
            payload: dict[str, object] = {"owner": owner, "detail": hold.detail}
            await self._ledger.append(
                LedgerEventDraft(
                    project_id=project_id,
                    cycle=project.cycle,
                    phase=project.phase,
                    kind=EventKind.ETERNITY_BACKED_OFF,
                    engine_id=None,
                    job_id=None,
                    causation_id=None,
                    correlation_id=DeliveryCorrelation().for_project(project_id).value,
                    provenance=Provenance.TRUSTED,
                    produced_at=self._clock.now(),
                    payload=payload,
                    digest=Ledger.digest_event(payload),
                )
            )
        except Exception as exc:  # noqa: BLE001 - a record is never worth a dead worker
            self._log.error("eternity.ledger_failed", error=type(exc).__name__)
