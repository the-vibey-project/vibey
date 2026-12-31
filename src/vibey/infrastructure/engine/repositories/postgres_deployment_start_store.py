# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A person sends a new or finished project to deployment, in one transaction (ADR-0146)."""

from datetime import UTC, datetime
from uuid import UUID, uuid4

from sqlalchemy import Text, cast, literal_column, select, update
from sqlalchemy.ext.asyncio import AsyncConnection

from vibey.application.engine.contracts.enqueue_request import EnqueueRequest
from vibey.application.engine.contracts.project_record import ProjectRecord
from vibey.domain.engine.contracts.transition_request import TransitionRequest
from vibey.domain.engine.models.checkout_held import CheckoutHeld
from vibey.domain.engine.models.deployment_decision import DeploymentDecision
from vibey.domain.engine.models.deployment_start_refused import DeploymentStartRefused
from vibey.domain.engine.models.effort import Effort
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.phase_state import PhaseState
from vibey.domain.engine.models.provenance import Provenance
from vibey.domain.engine.models.transition_evidence import TransitionEvidence
from vibey.domain.engine.services.correlation import Correlation
from vibey.domain.engine.services.deploy_skip import DeploySkip
from vibey.domain.engine.services.interfaces.delivery_correlation_interface import (
    DeliveryCorrelationInterface,
)
from vibey.domain.engine.services.job import Job
from vibey.domain.engine.services.ledger import Ledger
from vibey.domain.engine.services.phase_support import PhaseSupport
from vibey.infrastructure.engine.models.ledger_event_draft import LedgerEventDraft
from vibey.infrastructure.engine.repositories.interfaces.postgres_deployment_start_store_interface import (
    PostgresDeploymentStartStoreInterface,
)
from vibey.infrastructure.engine.repositories.interfaces.postgres_orm_interface import (
    PostgresOrmInterface,
)
from vibey.infrastructure.engine.repositories.ledger_repository import LedgerRepository
from vibey.infrastructure.engine.repositories.orm_tables import OrmTables
from vibey.infrastructure.engine.services.interfaces.event_appender_interface import (
    EventAppenderInterface,
)
from vibey.infrastructure.engine.services.interfaces.job_enqueue_on_connection_interface import (
    JobEnqueueOnConnectionInterface,
)
from vibey.infrastructure.engine.services.interfaces.project_transition_on_connection_interface import (
    ProjectTransitionOnConnectionInterface,
)


class PostgresDeploymentStartStore(PostgresDeploymentStartStoreInterface):
    FROM = (Phase.INTAKE.value, Phase.DONE.value)

    def __init__(
        self,
        orm: PostgresOrmInterface,
        *,
        projects: ProjectTransitionOnConnectionInterface,
        queue: JobEnqueueOnConnectionInterface,
        appender: EventAppenderInterface = LedgerRepository.default_event_appender(),
        correlation: DeliveryCorrelationInterface = Correlation.delivery_correlation(),
    ) -> None:
        self._orm = orm
        self._projects = projects
        self._queue = queue
        self._appender = appender
        self._correlation = correlation
        self._project_table = OrmTables().table("project")

    async def start(self, project_id: UUID, *, by: str) -> ProjectRecord:
        async with self._orm.transaction() as conn:
            table = self._project_table
            locked = select(
                cast(table.c["phase"], Text),
                table.c["cycle"],
                table.c["max_cycles"],
                table.c["updated_at"],
                table.c["repo_path"],
                table.c["config"],
            )
            row = (
                await conn.execute(locked.where(table.c["id"] == project_id).with_for_update())
            ).first()
            if row is None or row[0] not in PostgresDeploymentStartStore.FROM:
                said = "unknown" if row is None else f"in {row[0]}"
                raise DeploymentStartRefused(
                    f"project {project_id} is {said}: deployment can be started only for a new "
                    "project or a finished one"
                )
            phase, cycle = Phase(row[0]), row[1]
            self._guard(PhaseState(phase, cycle, row[2], row[3]))
            await self._refuse_a_held_checkout(conn, project_id, row[4])
            await conn.execute(
                update(table)
                .where(table.c["id"] == project_id)
                .values(config=DeploySkip.without(row[5]))
            )
            payload: dict[str, object] = {"choice": "deploy", "source": "deploy.start", "by": by}
            await self._appender.append(
                conn,
                LedgerEventDraft(
                    project_id=project_id,
                    cycle=cycle,
                    phase=phase,
                    kind=EventKind.DEPLOYMENT_OPTED_IN,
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
            settled = await self._projects.transition_on(
                conn, project_id, expected=phase, to=Phase.DEPLOY, guard="deploy start"
            )
            await self._queue.enqueue_on(
                conn,
                EnqueueRequest(
                    project_id=project_id,
                    cycle=cycle,
                    phase=Phase.DEPLOY,
                    kind="deploy.design",
                    # One per start: a project deployed twice is interviewed twice.
                    idempotency_key=Job.idempotency_key(
                        project_id, cycle, "deploy.design", f"start-{uuid4()}"
                    ),
                    requirement={"effort": Effort.HIGH.name.lower()},
                ),
            )
        await self._projects.announce(settled, expected=phase)
        return settled

    async def _refuse_a_held_checkout(
        self, conn: AsyncConnection, project_id: UUID, path: str
    ) -> None:
        """Only a finished project has let its checkout go. The unique index still decides a
        race; this names the holder for everyone else."""
        table = self._project_table
        holder = (
            await conn.execute(
                select(table.c["id"], cast(table.c["phase"], Text)).where(
                    table.c["repo_path"] == path,
                    table.c["id"] != project_id,
                    table.c["phase"].not_in(
                        (literal_column("'abandoned'"), literal_column("'done'"))
                    ),
                )
            )
        ).first()
        if holder is not None:
            raise CheckoutHeld(path, holder_id=holder[0], holder_phase=holder[1], reopening=True)

    @staticmethod
    def _guard(state: PhaseState) -> None:
        """The person running the command is the explicit opt-in the guard asks for."""
        outcome = PhaseSupport.evaluate_transition(
            state,
            TransitionRequest(
                Phase.DEPLOY,
                "deploy start",
                TransitionEvidence(deployment_decision=DeploymentDecision.OPTED_IN),
            ),
        )
        if outcome != PhaseSupport.ALLOWED:
            raise DeploymentStartRefused("; ".join(outcome.violations))
