# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Each use of the hub's web search and fetch, written to the ledger (ADR-0102, SP-ACP 9b).

A search or a fetch is recorded on the ledger of the **latest** project -- the one `vibey ledger
search` and `vibey ledger show` read when no project is named -- and, when the caller named a
project (`project_id`), on that project's too, deduplicated, in one transaction. The caller can
add a ledger, never take the latest away: a model steered to name some old project cannot keep
its record out of the person's default view. Filed under each project's cycle and phase, no
engine, no job, `trusted`: the hub did it. `vibey ledger search --kind WebFetched` finds it.

`ready` checks everything `record` needs before the hub acts: a latest project exists (else
`WebToolUnavailable`: no ledger to write to), a named project exists (else `UnknownProject`), and
every target is in a phase this vibey knows (else `WebToolUnavailable`), so the write that
follows the act fails only for a cause `ready` cannot see (the database itself). `record`
refuses the same way and rolls back: a record is never on one ledger and missing from another.

Declared by `interfaces/web_audit_interface.py`; the port it fills is the application's
`WebAuditPortInterface`.
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime
from typing import Any, Final
from uuid import UUID

from sqlalchemy import Select, select

from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.provenance import Provenance
from vibey.domain.engine.models.unknown_project import UnknownProject
from vibey.domain.engine.models.web_tool_unavailable import WebToolUnavailable
from vibey.domain.engine.services.correlation import Correlation
from vibey.domain.engine.services.interfaces.delivery_correlation_interface import (
    DeliveryCorrelationInterface,
)
from vibey.domain.engine.services.ledger import Ledger
from vibey.infrastructure.engine.controllers.interfaces.postgres_web_audit_interface import (
    PostgresWebAuditInterface,
)
from vibey.infrastructure.engine.models.ledger_event_draft import LedgerEventDraft
from vibey.infrastructure.engine.models.project_row_mapper import (
    ProjectRowMapper,
)
from vibey.infrastructure.engine.repositories.fleet_ledger_project import FleetLedgerProject
from vibey.infrastructure.engine.repositories.interfaces.postgres_orm_interface import (
    PostgresOrmInterface,
)
from vibey.infrastructure.engine.repositories.ledger_repository import LedgerRepository
from vibey.infrastructure.engine.repositories.orm_tables import OrmTables
from vibey.infrastructure.engine.repositories.project_repository import ProjectRepository
from vibey.infrastructure.engine.services.interfaces.event_appender_interface import (
    EventAppenderInterface,
)


class PostgresWebAudit(PostgresWebAuditInterface):
    """Declared by `interfaces/web_audit_interface.py::WebAuditInterface`."""

    NO_LEDGER: Final = (
        "the hub has no project ledger to record this use in, and it searches or fetches nothing "
        "it cannot record: start a project first"
    )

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

    async def ready(self, project_id: UUID | None) -> None:
        async with self._orm.connect() as conn:
            await self._targets(conn, project_id, lock=False)

    async def record(
        self,
        kind: EventKind,
        payload: Mapping[str, object],
        at: datetime,
        project_id: UUID | None,
    ) -> int:
        body = dict(payload)
        async with self._orm.transaction() as conn:
            projects = await self._targets(conn, project_id, lock=True)
            for project in projects:
                await self._appender.append(
                    conn,
                    LedgerEventDraft(
                        project_id=project.project_id,
                        cycle=project.cycle,
                        phase=project.phase,  # a known Phase: _targets refused any other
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
        return len(projects)

    async def _targets(self, conn: Any, project_id: UUID | None, *, lock: bool) -> list[Any]:
        """The latest project, and the named one when it is another, each in a phase this vibey
        knows; or the refusal that says which is missing."""
        latest = (await conn.execute(self._latest(lock=lock))).mappings().first()
        if latest is None:
            raise WebToolUnavailable(PostgresWebAudit.NO_LEDGER)
        rows = [latest]
        if project_id is not None and project_id != latest["id"]:
            statement = self._one(project_id, lock=lock)
            named = (await conn.execute(statement)).mappings().first()
            if named is None:
                raise UnknownProject(f"no project {project_id}")
            rows.append(named)
        projects = [self._rows.to_record(row) for row in rows]
        for project in projects:
            if not isinstance(project.phase, Phase):
                raise WebToolUnavailable(
                    f"project {project.project_id} is in a phase this vibey does not know, so the "
                    "hub cannot record a web use there and makes none; upgrade vibey"
                )
        return projects

    def _latest(self, *, lock: bool) -> Select[Any]:
        """The latest project, chosen exactly as `ProjectRepository.get_latest` chooses it."""
        projects = self._projects
        fleet = f"{FleetLedgerProject.REPO_PATH_PREFIX}%"
        statement = (
            select(projects)
            .where(projects.c["repo_path"].not_like(fleet))
            .order_by(projects.c["created_at"].desc(), projects.c["id"].desc())
            .limit(1)
        )
        return self._locked(statement, lock=lock)

    def _one(self, project_id: UUID, *, lock: bool) -> Select[Any]:
        statement = select(self._projects).where(self._projects.c["id"] == project_id)
        return self._locked(statement, lock=lock)

    @staticmethod
    def _locked(statement: Select[Any], *, lock: bool) -> Select[Any]:
        """`FOR KEY SHARE` at the write: the project cannot be deleted under its record."""
        return statement.with_for_update(read=True, key_share=True) if lock else statement
