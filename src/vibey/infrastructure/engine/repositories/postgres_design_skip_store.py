# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A project leaves DESIGN unfinished, in one transaction."""

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import Text, cast, func, select
from sqlalchemy.ext.asyncio import AsyncConnection

from vibey.application.engine.contracts.design_skip_report import DesignSkipReport
from vibey.application.engine.contracts.project_record import ProjectRecord
from vibey.application.engine.services.build_kickoff import BuildKickoff
from vibey.domain.engine.contracts.transition_request import TransitionRequest
from vibey.domain.engine.models.design_skip_refused import DesignSkipRefused
from vibey.domain.engine.models.direct_build import DirectBuild
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.job_state import JobState
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.phase_state import PhaseState
from vibey.domain.engine.models.provenance import Provenance
from vibey.domain.engine.models.transition_evidence import TransitionEvidence
from vibey.domain.engine.models.user_verdict import UserVerdict
from vibey.domain.engine.models.visual_decision import VisualDecision
from vibey.domain.engine.services.correlation import Correlation
from vibey.domain.engine.services.interfaces.delivery_correlation_interface import (
    DeliveryCorrelationInterface,
)
from vibey.domain.engine.services.ledger import Ledger
from vibey.domain.engine.services.phase_support import PhaseSupport
from vibey.infrastructure.engine.models.ledger_event_draft import LedgerEventDraft
from vibey.infrastructure.engine.repositories.interfaces.postgres_cycle_stop_interface import (
    PostgresCycleStopInterface,
)
from vibey.infrastructure.engine.repositories.interfaces.postgres_design_skip_store_interface import (
    PostgresDesignSkipStoreInterface,
)
from vibey.infrastructure.engine.repositories.interfaces.postgres_orm_interface import (
    PostgresOrmInterface,
)
from vibey.infrastructure.engine.repositories.ledger_repository import LedgerRepository
from vibey.infrastructure.engine.repositories.orm_tables import OrmTables
from vibey.infrastructure.engine.repositories.postgres_cycle_stop import PostgresCycleStop
from vibey.infrastructure.engine.services.interfaces.event_appender_interface import (
    EventAppenderInterface,
)
from vibey.infrastructure.engine.services.interfaces.job_enqueue_on_connection_interface import (
    JobEnqueueOnConnectionInterface,
)
from vibey.infrastructure.engine.services.interfaces.project_transition_on_connection_interface import (
    ProjectTransitionOnConnectionInterface,
)


class PostgresDesignSkipStore(PostgresDesignSkipStoreInterface):
    UNSETTLED = (
        JobState.READY.value,
        JobState.LEASED.value,
        JobState.AWAITING_HUMAN.value,
        JobState.AWAITING_CAPACITY.value,
    )

    def __init__(
        self,
        orm: PostgresOrmInterface,
        *,
        projects: ProjectTransitionOnConnectionInterface,
        queue: JobEnqueueOnConnectionInterface,
        appender: EventAppenderInterface = LedgerRepository.default_event_appender(),
        cycle_stop: PostgresCycleStopInterface = PostgresCycleStop(),
        correlation: DeliveryCorrelationInterface = Correlation.delivery_correlation(),
    ) -> None:
        self._orm = orm
        self._projects = projects
        self._queue = queue
        self._appender = appender
        self._cycle_stop = cycle_stop
        self._correlation = correlation
        tables = OrmTables()
        self._project_table = tables.table("project")
        self._job_table = tables.table("job")
        self._gate_table = tables.table("human_gate")

    async def preview(self, project_id: UUID) -> DesignSkipReport:
        async with self._orm.connect() as conn:
            rows = await self._design_jobs(conn, project_id, lock=False)
            gates = self._gate_table
            open_gates = await conn.scalar(
                select(func.count())
                .select_from(gates)
                .where(gates.c["project_id"] == project_id, gates.c["answered_at"].is_(None))
            )
        return DesignSkipReport(
            unfinished_jobs=len(rows),
            open_gates=int(open_gates or 0),
            running_jobs=sum(state == JobState.LEASED.value for _, state in rows),
        )

    async def skip(
        self, project_id: UUID, *, direct: DirectBuild, criteria: int, by: str
    ) -> ProjectRecord:
        async with self._orm.transaction() as conn:
            table = self._project_table
            locked = select(
                cast(table.c["phase"], Text),
                table.c["cycle"],
                table.c["max_cycles"],
                table.c["updated_at"],
            )
            row = (
                await conn.execute(locked.where(table.c["id"] == project_id).with_for_update())
            ).first()
            if row is None or row[0] != Phase.DESIGN.value:
                raise DesignSkipRefused(f"project {project_id} is no longer in design")
            jobs = await self._design_jobs(conn, project_id, lock=True)
            if any(state == JobState.LEASED.value for _, state in jobs):
                raise DesignSkipRefused(
                    "a DESIGN job started while skipping: stop it first with "
                    f"`vibey recover --project {project_id} --stop-workers`"
                )
            await self._cycle_stop.stop(
                conn, project_id, [job_id for job_id, _ in jobs], reason="design skipped", by=by
            )
            self._guard(PhaseState(Phase.DESIGN, row[1], row[2], row[3]), criteria)
            await self._declined_visual(conn, project_id, row[1], by)
            settled = await self._projects.transition_on(
                conn,
                project_id,
                expected=Phase.DESIGN,
                to=Phase.BUILD,
                guard="design skipped",
            )
            await self._queue.enqueue_on(
                conn, BuildKickoff.build_decompose_request(settled, direct)
            )
        await self._projects.announce(settled, expected=Phase.DESIGN)
        return settled

    @staticmethod
    def _guard(state: PhaseState, criteria: int) -> None:
        """DESIGN to BUILD's own guard: the open questions are withdrawn and its jobs
        cancelled by now, and the person asked for this."""
        outcome = PhaseSupport.evaluate_transition(
            state,
            TransitionRequest(
                Phase.BUILD,
                "design skipped",
                TransitionEvidence(
                    acceptance_criteria=criteria,
                    open_blocking_questions=0,
                    unsettled_design_jobs=0,
                    user_verdict=UserVerdict.ACCEPT,
                    visual_decision=VisualDecision.DECLINED,
                ),
            ),
        )
        if outcome != PhaseSupport.ALLOWED:
            raise DesignSkipRefused("; ".join(outcome.violations))

    async def _design_jobs(
        self, conn: AsyncConnection, project_id: UUID, *, lock: bool
    ) -> list[tuple[UUID, str]]:
        table = self._job_table
        statement = select(table.c["id"], cast(table.c["state"], Text)).where(
            table.c["project_id"] == project_id,
            cast(table.c["phase"], Text) == Phase.DESIGN.value,
            cast(table.c["state"], Text).in_(PostgresDesignSkipStore.UNSETTLED),
        )
        if lock:
            statement = statement.with_for_update()
        return [(row[0], row[1]) for row in (await conn.execute(statement)).all()]

    async def _declined_visual(
        self, conn: AsyncConnection, project_id: UUID, cycle: int, by: str
    ) -> None:
        """Skipping DESIGN declines the visual stage, and the ledger says who did."""
        payload: dict[str, object] = {"accepted_by": "design-skip", "by": by}
        await self._appender.append(
            conn,
            LedgerEventDraft(
                project_id=project_id,
                cycle=cycle,
                phase=Phase.DESIGN,
                kind=EventKind.VISUAL_DESIGN_DECLINED,
                engine_id=None,
                job_id=None,
                causation_id=None,
                correlation_id=self._correlation.for_project(project_id).value,
                provenance=Provenance.TRUSTED,
                produced_at=datetime.now(UTC),
                payload=payload,
                digest=Ledger.digest_event(payload),
            ),
        )
