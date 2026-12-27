# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from collections.abc import Mapping
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID, uuid4

from tests.application.fakes import FakeHumanGateRepository, FakeJobRepository
from tests.fakes.ledger import LedgerViews
from tests.fakes.ledger_repository import InMemoryLedgerRepository
from tests.fakes.projects import InMemoryProjectRepository
from tests.fakes.queue import InMemoryQueueStore
from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.contracts.project_record import ProjectRecord
from vibey.application.engine.models.failure import Failure
from vibey.application.engine.models.park import Park
from vibey.application.engine.models.success import Success
from vibey.application.engine.services.interfaces.clock_interface import ClockInterface
from vibey.application.engine.services.interfaces.phase_ledger_interface import PhaseLedgerInterface
from vibey.application.engine.services.review_deployment_choice_handler import (
    ReviewDeploymentChoiceHandler,
)
from vibey.domain.engine.models.effort import Effort
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.failure_class import FailureClass
from vibey.domain.engine.models.job_state import JobState
from vibey.domain.engine.models.ledger_event import LedgerEvent
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.provenance import Provenance

NOW = datetime(2026, 8, 15, tzinfo=UTC)


class FixedClock(ClockInterface):
    def now(self) -> datetime:
        return NOW


class CorruptedDeploymentLedger(PhaseLedgerInterface):
    """Fails to append or returns empty events to simulate ledger write failure."""

    async def all_for_project(self, project_id: UUID) -> tuple[LedgerEvent, ...]:
        return ()

    async def append_event(
        self,
        project_id: UUID,
        cycle: int,
        job_id: UUID,
        kind: EventKind,
        payload: Mapping[str, object],
    ) -> None:
        pass


def _make_job(
    *,
    project_id: UUID,
    cycle: int = 1,
) -> JobRecord:
    return JobRecord(
        id=uuid4(),
        project_id=project_id,
        cycle=cycle,
        phase=Phase.REVIEW,
        kind="review.deployment_choice",
        state=JobState.READY,
        priority=0,
        work_item_id=None,
        payload={},
        requirement={"effort": Effort.LOW.name.lower()},
        idempotency_key=f"key-{uuid4()}",
        attempts=0,
        max_attempts=7,
        run_after=NOW,
        lease_owner=None,
        lease_expires_at=None,
        assigned_engine=None,
        last_error=None,
        created_at=NOW,
        updated_at=NOW,
    )


def _queue() -> tuple[FakeJobRepository, FakeHumanGateRepository]:
    """The queue and the gates over one store, so an answered gate re-readies its job."""
    store = InMemoryQueueStore()
    return FakeJobRepository(store=store), FakeHumanGateRepository(store=store)


async def _park_and_answer(
    handler: ReviewDeploymentChoiceHandler,
    jobs: FakeJobRepository,
    gates: FakeHumanGateRepository,
    job: JobRecord,
    choice: str,
) -> None:
    """As a worker and a person do it: the job parks on its gate, and the answer wakes it."""
    jobs.store.jobs[job.id] = job
    jobs.lease(job.id, owner="worker", lease=timedelta(minutes=1))
    assert isinstance(await handler.handle(job), Park)
    assert await jobs.park(job.id, owner="worker")
    (gate,) = gates.raised
    await gates.answer(gate.gate_id, answer={"choice": choice}, answered_by="tester")
    woken = await jobs.get(job.id)
    assert woken is not None and woken.state is JobState.READY
    del jobs.store.jobs[job.id]  # so the queue holds only what the handler enqueues


def test_can_enqueue_deployment_design_guard() -> None:
    # No events -> False
    assert ReviewDeploymentChoiceHandler.can_enqueue_deployment_design(()) is False

    opt_in_event = LedgerEvent(
        event_id=uuid4(),
        project_id=uuid4(),
        cycle=1,
        phase=Phase.REVIEW,
        seq=1,
        kind=EventKind.DEPLOYMENT_OPTED_IN,
        engine_id=EngineId.CLAUDELOOP,
        job_id=uuid4(),
        causation_id=None,
        correlation_id=uuid4(),
        provenance=Provenance.TRUSTED,
        produced_at=NOW,
        payload={"choice": "deploy"},
        digest="abc",
    )
    assert ReviewDeploymentChoiceHandler.can_enqueue_deployment_design((opt_in_event,)) is True

    declined_event = LedgerEvent(
        event_id=uuid4(),
        project_id=uuid4(),
        cycle=1,
        phase=Phase.REVIEW,
        seq=2,
        kind=EventKind.DEPLOYMENT_DECLINED,
        engine_id=EngineId.CLAUDELOOP,
        job_id=uuid4(),
        causation_id=None,
        correlation_id=uuid4(),
        provenance=Provenance.TRUSTED,
        produced_at=NOW,
        payload={"choice": "local_only"},
        digest="abc",
    )
    # If declined comes later, opt-in is revoked
    assert (
        ReviewDeploymentChoiceHandler.can_enqueue_deployment_design((opt_in_event, declined_event))
        is False
    )


async def test_review_deployment_choice_opt_in_enqueues_deploy_design() -> None:
    project_id = uuid4()
    proj = ProjectRecord(
        project_id=project_id,
        name="p1",
        repo_path=Path("/tmp"),
        phase=Phase.REVIEW,
        cycle=1,
        max_cycles=5,
        config={},
        created_at=NOW,
        updated_at=NOW,
    )
    jobs, gates = _queue()
    ledger = LedgerViews.review(InMemoryLedgerRepository(None))
    projects = InMemoryProjectRepository(stored=(proj,))

    handler = ReviewDeploymentChoiceHandler(
        ledger=ledger,
        gates=gates,
        jobs=jobs,
        projects=projects,
        clock=FixedClock(),
    )
    job = _make_job(project_id=project_id)
    await _park_and_answer(handler, jobs, gates, job, "deploy")
    outcome = await handler.handle(job)  # Process answer
    assert isinstance(outcome, Success)
    assert outcome.result.get("decision") == "opted_in"

    # Enqueued deploy.design job for Phase 4
    enqueued = list(jobs._jobs.values())
    deploy_job = next((j for j in enqueued if j.kind == "deploy.design"), None)
    assert deploy_job is not None
    assert deploy_job.phase is Phase.DEPLOY

    # Transitions project to DEPLOY
    moved = await projects.get(project_id)
    assert moved is not None and moved.phase is Phase.DEPLOY


async def test_review_deployment_choice_opt_in_fails_if_guard_unmet() -> None:
    project_id = uuid4()
    proj = ProjectRecord(
        project_id=project_id,
        name="p1",
        repo_path=Path("/tmp"),
        phase=Phase.REVIEW,
        cycle=1,
        max_cycles=5,
        config={},
        created_at=NOW,
        updated_at=NOW,
    )
    jobs, gates = _queue()
    ledger = CorruptedDeploymentLedger()
    projects = InMemoryProjectRepository(stored=(proj,))

    handler = ReviewDeploymentChoiceHandler(
        ledger=ledger,
        gates=gates,
        jobs=jobs,
        projects=projects,
        clock=FixedClock(),
    )
    job = _make_job(project_id=project_id)
    await _park_and_answer(handler, jobs, gates, job, "deploy")
    outcome = await handler.handle(job)
    assert isinstance(outcome, Failure)
    assert outcome.failure_class == FailureClass.VIBEY
