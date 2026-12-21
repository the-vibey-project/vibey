# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import json
from collections.abc import Sequence
from uuid import UUID

import asyncpg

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
from vibey.infrastructure.engine.repositories.human_gate_repository_support import (
    HumanGateRepositorySupport,
)
from vibey.infrastructure.engine.repositories.interfaces.postgres_project_abandonment_store_interface import (
    PostgresProjectAbandonmentStoreInterface,
)
from vibey.infrastructure.engine.repositories.job_repository_support import JobRepositorySupport
from vibey.infrastructure.engine.repositories.ledger_repository import LedgerRepository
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
        pool: asyncpg.Pool,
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
        self._pool = pool
        self._projects = projects
        self._policy = policy
        self._drafts = drafts
        self._appender = appender
        self._rows = rows
        self._jobs = jobs

    async def preview(self, project_id: UUID) -> AbandonmentReport:
        async with self._pool.acquire() as conn:
            project = self._project(
                project_id, await conn.fetchrow(ProjectAbandonmentStoreSupport._PROJECT, project_id)
            )
            if self._decide(project) is AbandonmentVerdict.ALREADY_ABANDONED:
                return self._unchanged(project)
            jobs = await conn.fetch(
                ProjectAbandonmentStoreSupport._UNSETTLED, project_id, self._states()
            )
            gates = await conn.fetch(ProjectAbandonmentStoreSupport._OPEN_GATES, project_id)
            return AbandonmentReport(
                project=project,
                left=project.phase,
                already_abandoned=False,
                written=False,
                jobs=self._job_records(jobs),
                gates=tuple(HumanGateRepositorySupport._row_to_record(row) for row in gates),
            )

    async def abandon(
        self, project_id: UUID, *, reason: str, by: str, account: str
    ) -> AbandonmentReport:
        async with self._pool.acquire() as conn, conn.transaction():
            project = self._project(
                project_id,
                await conn.fetchrow(ProjectAbandonmentStoreSupport._LOCK_PROJECT, project_id),
            )
            if self._decide(project) is AbandonmentVerdict.ALREADY_ABANDONED:
                return self._unchanged(project, reason=reason, by=by, account=account)
            # `decide` returned ABANDON, which the phase machine allows only from a phase
            # it knows, so this reads the stored phase back as its member and never fails.
            left = Phase(project.phase.value)
            withdrawn = sorted(
                (
                    HumanGateRepositorySupport._row_to_record(row)
                    for row in await conn.fetch(
                        ProjectAbandonmentStoreSupport._WITHDRAW,
                        project_id,
                        json.dumps(self._policy.withdrawn_answer()),
                        by,
                        self._policy.request_id(project_id),
                    )
                ),
                key=lambda gate: (gate.raised_at, gate.gate_id),
            )
            jobs = self._job_records(
                await conn.fetch(
                    ProjectAbandonmentStoreSupport._LOCK_UNSETTLED, project_id, self._states()
                )
            )
            await conn.execute(ProjectAbandonmentStoreSupport._CANCEL, [job.id for job in jobs])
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

    def _decide(self, project: ProjectRecord) -> AbandonmentVerdict:
        return self._policy.decide(
            PhaseState(project.phase, project.cycle, project.max_cycles, project.updated_at)
        )

    def _states(self) -> list[str]:
        return sorted(self._policy.unsettled_states)

    def _job_records(self, rows: Sequence[asyncpg.Record]) -> tuple[JobRecord, ...]:
        return tuple(self._jobs.to_record(row) for row in rows)

    def _project(self, project_id: UUID, row: asyncpg.Record | None) -> ProjectRecord:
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
