# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Postgres-backed ULTRA controls (ADR-0063): the operator's start, Stop and no-cap
declaration, each one trusted ledger event.

One transaction per control: lock the project's row `FOR NO KEY UPDATE` (so two
controls never interleave and a running worker's ledger writes are never blocked, as
`project_budget_store.py` explains), then append the event on the same connection,
filed under the project's cycle and phase as the locked row holds them. `trusted`
because only vibey's own host command writes these kinds.
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime
from typing import ClassVar, Final
from uuid import UUID

from sqlalchemy import select

from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.provenance import Provenance
from vibey.domain.engine.models.unknown_project import UnknownProject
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
from vibey.infrastructure.engine.repositories.interfaces.postgres_ultra_control_store_interface import (
    PostgresUltraControlStoreInterface,
)
from vibey.infrastructure.engine.repositories.ledger_repository import LedgerRepository
from vibey.infrastructure.engine.repositories.orm_tables import OrmTables
from vibey.infrastructure.engine.repositories.project_repository import ProjectRepository
from vibey.infrastructure.engine.services.interfaces.event_appender_interface import (
    EventAppenderInterface,
)


class PostgresUltraControlStore(PostgresUltraControlStoreInterface):
    """Declared by `interfaces/ultra_control_store_interface.py`."""

    ULTRA_CONTROL_KINDS: Final = frozenset(
        {EventKind.ULTRA_STARTED, EventKind.ULTRA_STOPPED, EventKind.ULTRA_NO_CAP_CHANGED}
    )

    """The only kinds this store writes."""

    KINDS: ClassVar[frozenset[EventKind]] = ULTRA_CONTROL_KINDS
    """The kinds this store writes; `PostgresFailoverStore` names its own (ADR-0070)."""
    WHAT: ClassVar[str] = "an ULTRA control"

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

    async def record(
        self,
        project_id: UUID,
        kind: EventKind,
        payload: Mapping[str, object],
        *,
        at: datetime,
    ) -> None:
        if kind not in self.KINDS:
            raise ValueError(f"{kind.value} is not {self.WHAT}")
        async with self._orm.transaction() as conn:
            # FOR NO KEY UPDATE: never blocks the KEY SHARE an event or a job takes.
            statement = (
                select(self._projects)
                .where(self._projects.c["id"] == project_id)
                .with_for_update(key_share=True)
            )
            row = (await conn.execute(statement)).mappings().first()
            if row is None:
                raise UnknownProject(f"unknown project {project_id}")
            project = self._rows.to_record(dict(row))
            if not isinstance(project.phase, Phase):
                raise WrongPhase(
                    f"project {project_id} is in phase {project.phase.value!r}, which this "
                    f"vibey does not know; it will not record {self.WHAT} there"
                )
            body = dict(payload)
            await self._appender.append(
                conn,
                LedgerEventDraft(
                    project_id=project_id,
                    cycle=project.cycle,
                    phase=project.phase,
                    kind=kind,
                    engine_id=None,
                    job_id=None,
                    causation_id=None,
                    correlation_id=self._correlation.for_project(project_id).value,
                    provenance=Provenance.TRUSTED,
                    produced_at=at,
                    payload=body,
                    digest=Ledger.digest_event(body),
                ),
            )
