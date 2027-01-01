# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A project's stored settings, refreshed in one transaction with whatever it stops."""

from collections.abc import Mapping, Sequence
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import Text, cast, func, select, update
from sqlalchemy.ext.asyncio import AsyncConnection

from vibey.application.engine.contracts.config_refresh_report import ConfigRefreshReport
from vibey.application.engine.contracts.enqueue_request import EnqueueRequest
from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.contracts.project_record import ProjectRecord
from vibey.domain.engine.models.config_refresh_refused import ConfigRefreshRefused
from vibey.domain.engine.models.direct_build import DirectBuild
from vibey.domain.engine.models.effort import Effort
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.job_state import JobState
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.provenance import Provenance
from vibey.domain.engine.models.unknown_project import UnknownProject
from vibey.domain.engine.services.config_refresh import ConfigRefresh
from vibey.domain.engine.services.correlation import Correlation
from vibey.domain.engine.services.interfaces.config_refresh_interface import (
    ConfigRefreshInterface,
)
from vibey.domain.engine.services.interfaces.delivery_correlation_interface import (
    DeliveryCorrelationInterface,
)
from vibey.domain.engine.services.job import Job
from vibey.domain.engine.services.ledger import Ledger
from vibey.infrastructure.engine.models.ledger_event_draft import LedgerEventDraft
from vibey.infrastructure.engine.models.project_row_mapper import ProjectRowMapper
from vibey.infrastructure.engine.repositories.interfaces.postgres_cycle_stop_interface import (
    PostgresCycleStopInterface,
)
from vibey.infrastructure.engine.repositories.interfaces.postgres_orm_interface import (
    PostgresOrmInterface,
)
from vibey.infrastructure.engine.repositories.interfaces.postgres_project_config_store_interface import (
    PostgresProjectConfigStoreInterface,
)
from vibey.infrastructure.engine.repositories.job_repository_support import JobRepositorySupport
from vibey.infrastructure.engine.repositories.ledger_repository import LedgerRepository
from vibey.infrastructure.engine.repositories.orm_tables import OrmTables
from vibey.infrastructure.engine.repositories.postgres_cycle_stop import PostgresCycleStop
from vibey.infrastructure.engine.repositories.project_repository import ProjectRepository
from vibey.infrastructure.engine.services.interfaces.event_appender_interface import (
    EventAppenderInterface,
)
from vibey.infrastructure.engine.services.interfaces.job_enqueue_on_connection_interface import (
    JobEnqueueOnConnectionInterface,
)
from vibey.infrastructure.engine.services.interfaces.job_row_mapper_interface import (
    JobRowMapperInterface,
)
from vibey.infrastructure.engine.services.interfaces.project_transition_on_connection_interface import (
    ProjectTransitionOnConnectionInterface,
)


class PostgresProjectConfigStore(PostgresProjectConfigStoreInterface):
    UNSETTLED = tuple(
        state.value
        for state in (
            JobState.READY,
            JobState.LEASED,
            JobState.AWAITING_HUMAN,
            JobState.AWAITING_CAPACITY,
        )
    )

    def __init__(
        self,
        orm: PostgresOrmInterface,
        *,
        projects: ProjectTransitionOnConnectionInterface,
        queue: JobEnqueueOnConnectionInterface,
        rules: ConfigRefreshInterface = ConfigRefresh(),
        appender: EventAppenderInterface = LedgerRepository.default_event_appender(),
        rows: ProjectRowMapper = ProjectRepository.project_rows(),
        jobs: JobRowMapperInterface = JobRepositorySupport.job_rows(),
        correlation: DeliveryCorrelationInterface = Correlation.delivery_correlation(),
        cycle_stop: PostgresCycleStopInterface = PostgresCycleStop(),
    ) -> None:
        self._correlation = correlation
        self._cycle_stop = cycle_stop
        self._orm = orm
        tables = OrmTables()
        self._project_table = tables.table("project")
        self._job_table = tables.table("job")
        self._gate_table = tables.table("human_gate")
        self._projects = projects
        self._queue = queue
        self._rules = rules
        self._appender = appender
        self._rows = rows
        self._jobs = jobs

    async def preview(
        self,
        project_id: UUID,
        *,
        declared: Mapping[str, object],
        tables: Sequence[str],
        replan: bool,
    ) -> ConfigRefreshReport:
        async with self._orm.connect() as conn:
            report, _ = await self._judge(
                conn, project_id, declared, tables, replan=replan, lock=False
            )
        return report

    async def refresh(
        self,
        project_id: UUID,
        *,
        declared: Mapping[str, object],
        tables: Sequence[str],
        replan: bool,
        reason: str,
        by: str,
        account: str,
    ) -> ConfigRefreshReport:
        async with self._orm.transaction() as conn:
            judged, jobs = await self._judge(
                conn, project_id, declared, tables, replan=replan, lock=True
            )
            if judged.blockers:
                raise ConfigRefreshRefused("; ".join(judged.blockers))
            before = judged.project
            table = self._project_table
            write = (
                update(table)
                .where(table.c["id"] == project_id)
                .values(
                    config=self._rules.merged(before.config, judged.changes),
                    updated_at=func.now(),
                )
                .returning(*table.c)
            )
            settled = self._record(project_id, (await conn.execute(write)).mappings().first())
            if replan:
                direct = await self._direct(conn, project_id, before.cycle)
                settled = await self._replan(
                    conn, settled, jobs, reason=reason, by=by, direct=direct
                )
            payload: dict[str, object] = {
                "tables": {change.table: list(change.keys) for change in judged.changes},
                "replanned": replan,
                "cycle": settled.cycle,
                "cancelled_jobs": [str(job.id) for job in jobs] if replan else [],
                "reason": reason,
                "by": by,
                "account": account,
            }
            await self._appender.append(
                conn, self._draft(settled, EventKind.PROJECT_CONFIG_REFRESHED, payload)
            )
        if replan:
            await self._projects.announce(settled, expected=Phase.BUILD)
        return ConfigRefreshReport(
            project=settled,
            changes=judged.changes,
            blockers=(),
            unfinished_jobs=judged.unfinished_jobs,
            open_gates=judged.open_gates,
            replan=replan,
            written=True,
        )

    async def plan_again(
        self, project_id: UUID, *, cycle: int, keep_job_id: UUID, notes: str, by: str
    ) -> tuple[str, ...]:
        async with self._orm.transaction() as conn:
            table = self._project_table
            statement = select(table).where(table.c["id"] == project_id)
            project = self._record(
                project_id,
                (await conn.execute(statement.with_for_update(key_share=True))).mappings().first(),
            )
            if project.cycle != cycle:
                return ()  # an earlier attempt of the same answer already moved it on
            jobs = tuple(
                job
                for job in await self._unsettled(conn, project_id, lock=True)
                if job.id != keep_job_id
            )
            blockers = self._rules.blockers(
                phase=project.phase,
                cycle=project.cycle,
                max_cycles=project.max_cycles,
                stored=project.config,
                changes=(),
                planned=(),
                leased=sum(job.state is JobState.LEASED for job in jobs),
                replan=True,
            )
            if await self._direct(conn, project_id, cycle) is not None:
                blockers += ("this plan is your own, so planning it again would only repeat it",)
            if blockers:
                return blockers
            reason = notes or "the plan was sent back"
            settled = await self._replan(conn, project, jobs, reason=reason, by=by, direct=None)
            payload: dict[str, object] = {
                "decision_id": f"d_replan_{cycle}",
                "title": "a person sent the plan back to be made again",
                "choice": "replan",
                "rationale": reason,
                "by": by,
            }
            await self._appender.append(
                conn,
                self._draft(settled, EventKind.DECISION_RECORDED, payload),
            )
        await self._projects.announce(settled, expected=Phase.BUILD)
        return ()

    def _draft(
        self, project: ProjectRecord, kind: EventKind, payload: dict[str, object]
    ) -> LedgerEventDraft:
        return LedgerEventDraft(
            project_id=project.project_id,
            cycle=project.cycle,
            phase=Phase(project.phase.value),  # `blockers` refused any other
            kind=kind,
            engine_id=None,
            job_id=None,
            causation_id=None,
            correlation_id=self._correlation.for_project(project.project_id).value,
            provenance=Provenance.TRUSTED,
            produced_at=datetime.now(UTC),
            payload=payload,
            digest=Ledger.digest_event(payload),
        )

    async def _replan(
        self,
        conn: AsyncConnection,
        project: ProjectRecord,
        jobs: Sequence[JobRecord],
        *,
        reason: str,
        by: str,
        direct: DirectBuild | None,
    ) -> ProjectRecord:
        """Stop this cycle's work and queue the next cycle's plan, as the review
        loop-back does: a new cycle, so no job or item key is written twice."""
        await self._cycle_stop.stop(
            conn, project.project_id, [job.id for job in jobs], reason="replanned", by=by
        )
        cycle = project.cycle + 1
        settled = await self._projects.transition_on(
            conn,
            project.project_id,
            expected=Phase.BUILD,
            to=Phase.BUILD,
            cycle=cycle,
            guard="replan",
        )
        await self._queue.enqueue_on(
            conn,
            EnqueueRequest(
                project_id=project.project_id,
                cycle=cycle,
                phase=Phase.BUILD,
                kind="build.decompose",
                idempotency_key=Job.idempotency_key(
                    project.project_id, cycle, "build.decompose", "entry"
                ),
                requirement={"effort": Effort.STANDARD.name.lower()},
                payload={} if direct is None else {DirectBuild.PAYLOAD_KEY: direct.to_payload()},
            ),
        )
        return settled

    async def _direct(
        self, conn: AsyncConnection, project_id: UUID, cycle: int
    ) -> DirectBuild | None:
        """The request this cycle was built directly from (`vibey new --build`), if any."""
        table = self._job_table
        statement = select(table).where(
            table.c["project_id"] == project_id,
            table.c["cycle"] == cycle,
            table.c["kind"].in_(("build.decompose", "build.plan")),
        )
        for row in (await conn.execute(statement)).mappings().all():
            raw = self._jobs.to_record(dict(row)).payload.get(DirectBuild.PAYLOAD_KEY)
            if isinstance(raw, Mapping):
                return DirectBuild.from_payload(raw)
        return None

    async def _judge(
        self,
        conn: AsyncConnection,
        project_id: UUID,
        declared: Mapping[str, object],
        tables: Sequence[str],
        *,
        replan: bool,
        lock: bool,
    ) -> tuple[ConfigRefreshReport, tuple[JobRecord, ...]]:
        table = self._project_table
        statement = select(table).where(table.c["id"] == project_id)
        if lock:
            statement = statement.with_for_update(key_share=True)
        project = self._record(project_id, (await conn.execute(statement)).mappings().first())
        jobs = await self._unsettled(conn, project_id, lock=lock)
        gates = self._gate_table
        open_gates = await conn.scalar(
            select(func.count())
            .select_from(gates)
            .where(gates.c["project_id"] == project_id, gates.c["answered_at"].is_(None))
        )
        changes = self._rules.changes(project.config, declared, tables)
        planned = tuple(
            pair
            for job in jobs
            if job.cycle == project.cycle
            for pair in self._rules.commands(str(job.work_item_id), job.payload)
        )
        blockers = self._rules.blockers(
            phase=project.phase,
            cycle=project.cycle,
            max_cycles=project.max_cycles,
            stored=project.config,
            changes=changes,
            planned=planned,
            leased=sum(job.state is JobState.LEASED for job in jobs),
            replan=replan,
            kept=await self._kept_commands(conn, project_id, project.cycle) if replan else (),
        )
        report = ConfigRefreshReport(
            project=project,
            changes=changes,
            blockers=blockers,
            unfinished_jobs=len(jobs),
            open_gates=int(open_gates or 0),
            replan=replan,
        )
        return report, jobs

    async def _kept_commands(
        self, conn: AsyncConnection, project_id: UUID, cycle: int
    ) -> tuple[tuple[str, str], ...]:
        """The commands a person gave a direct build: re-planning reuses them as written."""
        direct = await self._direct(conn, project_id, cycle)
        if direct is None:
            return ()
        return tuple(("direct", command) for command in direct.checks) + tuple(
            (item.item_id, command)
            for item in direct.items
            for command in item.verification.commands
        )

    async def _unsettled(
        self, conn: AsyncConnection, project_id: UUID, *, lock: bool
    ) -> tuple[JobRecord, ...]:
        table = self._job_table
        statement = (
            select(table)
            .where(
                table.c["project_id"] == project_id,
                cast(table.c["state"], Text).in_(PostgresProjectConfigStore.UNSETTLED),
            )
            .order_by(table.c["created_at"], table.c["id"])
        )
        if lock:
            statement = statement.with_for_update()
        rows = (await conn.execute(statement)).mappings().all()
        return tuple(self._jobs.to_record(dict(row)) for row in rows)

    def _record(self, project_id: UUID, row: Mapping[Any, Any] | None) -> ProjectRecord:
        if row is None:
            raise UnknownProject(f"unknown project {project_id}")
        return self._rows.to_record(dict(row))
