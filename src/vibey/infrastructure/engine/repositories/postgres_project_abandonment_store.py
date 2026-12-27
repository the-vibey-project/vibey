# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Mapping, Sequence
from typing import Any
from uuid import UUID

from sqlalchemy import ColumnElement, Text, cast, func, select, update
from sqlalchemy.ext.asyncio import AsyncConnection

from vibey.application.engine.contracts.abandonment_report import AbandonmentReport
from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.contracts.project_record import ProjectRecord
from vibey.domain.engine.models.abandonment_verdict import AbandonmentVerdict
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.phase_state import PhaseState
from vibey.domain.engine.models.unknown_project import UnknownProject
from vibey.domain.engine.services.abandonment import Abandonment
from vibey.domain.engine.services.interfaces.abandonment_policy_interface import (
    AbandonmentPolicyInterface,
)
from vibey.infrastructure.engine.models.project_row_mapper import (
    ProjectRowMapper,
)
from vibey.infrastructure.engine.repositories.human_gate_row_mapper import HumanGateRowMapper
from vibey.infrastructure.engine.repositories.interfaces.postgres_orm_interface import (
    PostgresOrmInterface,
)
from vibey.infrastructure.engine.repositories.interfaces.postgres_project_abandonment_store_interface import (
    PostgresProjectAbandonmentStoreInterface,
)
from vibey.infrastructure.engine.repositories.job_repository_support import JobRepositorySupport
from vibey.infrastructure.engine.repositories.ledger_repository import LedgerRepository
from vibey.infrastructure.engine.repositories.orm_tables import OrmTables
from vibey.infrastructure.engine.repositories.project_abandonment_store_support import (
    ProjectAbandonmentStoreSupport,
)
from vibey.infrastructure.engine.repositories.project_repository import ProjectRepository
from vibey.infrastructure.engine.services.interfaces.event_appender_interface import (
    EventAppenderInterface,
)
from vibey.infrastructure.engine.services.interfaces.gate_withdrawn_draft_builder_interface import (
    GateWithdrawnDraftBuilderInterface,
)
from vibey.infrastructure.engine.services.interfaces.job_row_mapper_interface import (
    JobRowMapperInterface,
)
from vibey.infrastructure.engine.services.interfaces.project_transition_on_connection_interface import (
    ProjectTransitionOnConnectionInterface,
)


class PostgresProjectAbandonmentStore(PostgresProjectAbandonmentStoreInterface):
    """Abandons a project atomically with everything it stops. Built only inside
    `bootstrap.build_app`, and handed only to the abandonment service."""

    def __init__(
        self,
        orm: PostgresOrmInterface,
        *,
        projects: ProjectTransitionOnConnectionInterface,
        policy: AbandonmentPolicyInterface = Abandonment.abandonment_policy(),
        drafts: GateWithdrawnDraftBuilderInterface | None = None,
        appender: EventAppenderInterface = LedgerRepository.default_event_appender(),
        rows: ProjectRowMapper = ProjectRepository.project_rows(),
        jobs: JobRowMapperInterface = JobRepositorySupport.job_rows(),
    ) -> None:
        if drafts is None:
            drafts = ProjectAbandonmentStoreSupport.gate_withdrawn_drafts()
        self._orm = orm
        tables = OrmTables()
        self._project_table = tables.table("project")
        self._job_table = tables.table("job")
        self._gate_table = tables.table("human_gate")
        self._projects = projects
        self._policy = policy
        self._drafts = drafts
        self._appender = appender
        self._rows = rows
        self._jobs = jobs

    async def preview(self, project_id: UUID) -> AbandonmentReport:
        async with self._orm.connect() as conn:
            project = self._project(project_id, await self._read_project(conn, project_id))
            if self._decide(project) is AbandonmentVerdict.ALREADY_ABANDONED:
                return self._unchanged(project)
            jobs = await self._unsettled_jobs(conn, project_id, lock=False)
            gates = self._gate_table
            open_gates = (
                select(gates)
                .where(*self._open_gates(project_id))
                .order_by(gates.c["raised_at"], gates.c["gate_id"])
            )
            rows = (await conn.execute(open_gates)).mappings().all()
            return AbandonmentReport(
                project=project,
                left=project.phase,
                already_abandoned=False,
                written=False,
                jobs=jobs,
                gates=tuple(HumanGateRowMapper().read(dict(row)) for row in rows),
            )

    async def abandon(
        self, project_id: UUID, *, reason: str, by: str, account: str
    ) -> AbandonmentReport:
        async with self._orm.transaction() as conn:
            project = self._project(
                project_id, await self._read_project(conn, project_id, lock=True)
            )
            if self._decide(project) is AbandonmentVerdict.ALREADY_ABANDONED:
                return self._unchanged(project, reason=reason, by=by, account=account)
            # `decide` returned ABANDON, which the phase machine allows only from a phase
            # it knows, so this reads the stored phase back as its member and never fails.
            left = Phase(project.phase.value)
            gates = self._gate_table
            withdraw = (
                update(gates)
                .where(*self._open_gates(project_id))
                .values(
                    answer=self._policy.withdrawn_answer(),
                    answered_at=func.now(),
                    answered_by=by,
                    answer_request_id=self._policy.request_id(project_id),
                )
                .returning(*gates.c)
            )
            withdrawn = sorted(
                (
                    HumanGateRowMapper().read(dict(row))
                    for row in (await conn.execute(withdraw)).mappings().all()
                ),
                key=lambda gate: (gate.raised_at, gate.gate_id),
            )
            jobs = await self._unsettled_jobs(conn, project_id, lock=True)
            table = self._job_table
            await conn.execute(
                update(table)
                .where(table.c["id"].in_([job.id for job in jobs]))
                .values(
                    state="cancelled",
                    lease_owner=None,
                    lease_expires_at=None,
                    updated_at=func.now(),
                )
            )
            settled = await self._projects.transition_on(
                conn,
                project_id,
                expected=left,
                to=Phase.ABANDONED,
                guard=self._policy.guard,
                attribution=self._policy.transition_attribution(
                    reason=reason,
                    by=by,
                    account=account,
                    cancelled_jobs=[job.id for job in jobs],
                    withdrawn_gates=[gate.gate_id for gate in withdrawn],
                ),
            )
            for gate in withdrawn:
                await self._appender.append(
                    conn, self._drafts.build(settled, gate, by=by, account=account)
                )
        await self._projects.announce(settled, expected=left)
        return AbandonmentReport(
            project=settled,
            left=left,
            already_abandoned=False,
            written=True,
            jobs=jobs,
            gates=tuple(withdrawn),
            reason=reason,
            by=by,
            account=account,
        )

    async def _read_project(
        self, conn: AsyncConnection, project_id: UUID, *, lock: bool = False
    ) -> Mapping[str, Any] | None:
        statement = select(self._project_table).where(self._project_table.c["id"] == project_id)
        if lock:
            # FOR NO KEY UPDATE: never blocks the KEY SHARE an event or a job takes.
            statement = statement.with_for_update(key_share=True)
        row = (await conn.execute(statement)).mappings().first()
        return None if row is None else dict(row)

    async def _unsettled_jobs(
        self, conn: AsyncConnection, project_id: UUID, *, lock: bool
    ) -> tuple[JobRecord, ...]:
        jobs = self._job_table
        statement = (
            select(jobs)
            .where(
                jobs.c["project_id"] == project_id,
                cast(jobs.c["state"], Text).in_(self._states()),
            )
            .order_by(jobs.c["created_at"], jobs.c["id"])
        )
        if lock:
            statement = statement.with_for_update()
        rows = (await conn.execute(statement)).mappings().all()
        return self._job_records([dict(row) for row in rows])

    def _open_gates(self, project_id: UUID) -> tuple[ColumnElement[bool], ...]:
        gates = self._gate_table
        return (gates.c["project_id"] == project_id, gates.c["answered_at"].is_(None))

    def _decide(self, project: ProjectRecord) -> AbandonmentVerdict:
        return self._policy.decide(
            PhaseState(project.phase, project.cycle, project.max_cycles, project.updated_at)
        )

    def _states(self) -> list[str]:
        return sorted(self._policy.unsettled_states)

    def _job_records(self, rows: Sequence[Mapping[str, Any]]) -> tuple[JobRecord, ...]:
        return tuple(self._jobs.to_record(row) for row in rows)

    def _project(self, project_id: UUID, row: Mapping[str, Any] | None) -> ProjectRecord:
        if row is None:
            raise UnknownProject(f"unknown project {project_id}")
        return self._rows.to_record(row)

    @staticmethod
    def _unchanged(
        project: ProjectRecord,
        *,
        reason: str | None = None,
        by: str | None = None,
        account: str | None = None,
    ) -> AbandonmentReport:
        return AbandonmentReport(
            project=project,
            left=project.phase,
            already_abandoned=True,
            written=False,
            reason=reason,
            by=by,
            account=account,
        )
