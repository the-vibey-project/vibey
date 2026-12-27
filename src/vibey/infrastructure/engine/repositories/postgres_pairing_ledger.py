# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Pairing and revocation, written to the ledger (ADR-0068).

A pairing is host-wide: a paired device may read every project its scopes cover. So each
`HubDevicePaired` and `HubDeviceRevoked` is appended to every project's ledger, in one
transaction, so each project's own history says which devices could reach it and from
when. The payload names the device, the name it gave, its scopes and who acted; never
its key. Filed like `BudgetCapChanged`: under the project's cycle and phase, no engine,
no job, `trusted` -- the host did it, through vibey's own hub.

A project in a phase this vibey does not know refuses the write, and the transaction
rolls back: writers stay strict (vibey#287), so a pairing is never recorded in some
projects and silently missing from others.
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime

from sqlalchemy import select

from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.provenance import Provenance
from vibey.domain.engine.models.wrong_phase import WrongPhase
from vibey.domain.engine.services.correlation import Correlation
from vibey.domain.engine.services.interfaces.delivery_correlation_interface import (
    DeliveryCorrelationInterface,
)
from vibey.domain.engine.services.ledger import Ledger
from vibey.infrastructure.engine.models.ledger_event_draft import LedgerEventDraft
from vibey.infrastructure.engine.models.project_row_mapper import (
    ProjectRowMapper,
)
from vibey.infrastructure.engine.repositories.interfaces.postgres_orm_interface import (
    PostgresOrmInterface,
)
from vibey.infrastructure.engine.repositories.interfaces.postgres_pairing_ledger_interface import (
    PostgresPairingLedgerInterface,
)
from vibey.infrastructure.engine.repositories.ledger_repository import LedgerRepository
from vibey.infrastructure.engine.repositories.orm_tables import OrmTables
from vibey.infrastructure.engine.repositories.project_repository import ProjectRepository
from vibey.infrastructure.engine.services.interfaces.event_appender_interface import (
    EventAppenderInterface,
)


class PostgresPairingLedger(PostgresPairingLedgerInterface):
    """Appends one pairing event to every project's ledger, atomically.

    Declared by `interfaces/pairing_interface.py::PairingLedgerInterface`."""

    def __init__(
        self,
        orm: PostgresOrmInterface,
        *,
        appender: EventAppenderInterface = LedgerRepository.default_event_appender(),
        rows: ProjectRowMapper = ProjectRepository.project_rows(),
        correlation: DeliveryCorrelationInterface = Correlation.delivery_correlation(),
    ) -> None:
        self._orm = orm
        self._projects = OrmTables().table("project")
        self._appender = appender
        self._rows = rows
        self._correlation = correlation

    async def record(self, kind: EventKind, payload: Mapping[str, object], at: datetime) -> int:
        """Appends `kind` with `payload` to every project; the number of projects written."""
        body = dict(payload)
        written = 0
        async with self._orm.transaction() as conn:
            # FOR KEY SHARE, in id order: a project cannot be removed under the pairing.
            statement = (
                select(self._projects)
                .order_by(self._projects.c["id"])
                .with_for_update(read=True, key_share=True)
            )
            for row in (await conn.execute(statement)).mappings().all():
                project = self._rows.to_record(dict(row))
                if not isinstance(project.phase, Phase):
                    raise WrongPhase(
                        f"project {project.project_id} is in phase {project.phase.value!r}, "
                        "which this vibey does not know; it will not record a pairing there"
                    )
                await self._appender.append(
                    conn,
                    LedgerEventDraft(
                        project_id=project.project_id,
                        cycle=project.cycle,
                        phase=project.phase,
                        kind=kind,
                        engine_id=None,
                        job_id=None,
                        causation_id=None,
                        correlation_id=self._correlation.for_project(project.project_id).value,
                        provenance=Provenance.TRUSTED,
                        produced_at=at,
                        payload=body,
                        digest=Ledger.digest_event(body),
                    ),
                )
                written += 1
        return written
