# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID, uuid4

import pytest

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


def _make_job(
    *,
    project_id: UUID,
    cycle: int = 1,
    kind: str = "review.deployment_choice",
) -> JobRecord:
    return JobRecord(
        id=uuid4(),
        project_id=project_id,
        cycle=cycle,
        phase=Phase.REVIEW,
        kind=kind,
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


def _holding(project: ProjectRecord) -> InMemoryProjectRepository:
    return InMemoryProjectRepository(stored=(project,))


async def _phase(projects: InMemoryProjectRepository, project_id: UUID) -> Phase:
    record = await projects.get(project_id)
    assert record is not None
    return record.phase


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


async def test_review_deployment_choice_handler_rejects_wrong_kind() -> None:
    project_id = uuid4()
    jobs, gates = _queue()
    handler = ReviewDeploymentChoiceHandler(
        ledger=LedgerViews.review(InMemoryLedgerRepository(None)),
        gates=gates,
        jobs=jobs,
        projects=_holding(
            ProjectRecord(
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
        ),
        clock=FixedClock(),
    )
    outcome = await handler.handle(_make_job(project_id=project_id, kind="review.demo"))
    assert isinstance(outcome, Failure)
    assert outcome.failure_class == FailureClass.VIBEY


async def test_review_deployment_choice_handler_parks_with_no_default_as_yes() -> None:
    project_id = uuid4()
    jobs, gates = _queue()
    handler = ReviewDeploymentChoiceHandler(
        ledger=LedgerViews.review(InMemoryLedgerRepository(None)),
        gates=gates,
        jobs=jobs,
        projects=_holding(
            ProjectRecord(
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
        ),
        clock=FixedClock(),
    )
    job = _make_job(project_id=project_id)
    # First call: raises gate and parks
    outcome1 = await handler.handle(job)
    assert isinstance(outcome1, Park)
    assert outcome1.request.default_answer == "local_only"
    assert "local_only" in outcome1.request.options
    assert "deploy" in outcome1.request.options

    # Second call without answer: parks on existing gate
    outcome2 = await handler.handle(job)
    assert isinstance(outcome2, Park)


async def test_review_deployment_choice_opt_out_reaches_done_with_local_completion() -> None:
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
    history = InMemoryLedgerRepository(None)
    ledger = LedgerViews.review(history)
    projects = _holding(proj)
    choice = "local_only"

    handler = ReviewDeploymentChoiceHandler(
        ledger=ledger,
        gates=gates,
        jobs=jobs,
        projects=projects,
        clock=FixedClock(),
    )
    job = _make_job(project_id=project_id)
    await _park_and_answer(handler, jobs, gates, job, choice)
    outcome = await handler.handle(job)
    assert isinstance(outcome, Success)
    assert outcome.result.get("completion_mode") == "local"
    assert outcome.result.get("decision") == "declined"

    # Ledger recorded DeploymentDeclined
    events = [event.kind for event in history.events]
    assert EventKind.DEPLOYMENT_DECLINED in events
    assert EventKind.DEPLOYMENT_OPTED_IN not in events

    # Project transitioned to DONE
    assert await _phase(projects, project_id) is Phase.DONE

    # Enqueued NO deployment jobs
    enqueued = list(jobs._jobs.values())
    assert len(enqueued) == 0


async def test_review_deployment_choice_opt_in_records_event() -> None:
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
    history = InMemoryLedgerRepository(None)
    ledger = LedgerViews.review(history)
    projects = _holding(proj)
    choice = "deploy"

    handler = ReviewDeploymentChoiceHandler(
        ledger=ledger,
        gates=gates,
        jobs=jobs,
        projects=projects,
        clock=FixedClock(),
    )
    job = _make_job(project_id=project_id)
    await _park_and_answer(handler, jobs, gates, job, choice)
    outcome = await handler.handle(job)
    assert isinstance(outcome, Success)
    assert outcome.result.get("decision") == "opted_in"
    assert outcome.result.get("completion_mode") == "deploy"

    # Ledger recorded DeploymentOptedIn
    events = [event.kind for event in history.events]
    assert EventKind.DEPLOYMENT_OPTED_IN in events
    assert EventKind.DEPLOYMENT_DECLINED not in events


async def test_review_deployment_choice_opt_in_skips_transition_without_transition_method() -> None:
    project_id = uuid4()
    jobs, gates = _queue()
    history = InMemoryLedgerRepository(
        None,
        stored=(
            LedgerEvent(
                event_id=uuid4(),
                project_id=project_id,
                cycle=1,
                phase=Phase.REVIEW,
                seq=1,
                kind=EventKind.VERDICT_RENDERED,
                engine_id=EngineId.CLAUDELOOP,
                job_id=uuid4(),
                causation_id=None,
                correlation_id=uuid4(),
                provenance=Provenance.TRUSTED,
                produced_at=NOW,
                payload={"complete": False},
                digest="abc",
            ),
        ),
    )

    ledger = LedgerViews.review(history)
    handler = ReviewDeploymentChoiceHandler(
        ledger=ledger,
        gates=gates,
        jobs=jobs,
        projects=object(),
        clock=FixedClock(),
    )
    job = _make_job(project_id=project_id)
    await _park_and_answer(handler, jobs, gates, job, "deploy")
    outcome = await handler.handle(job)
    assert isinstance(outcome, Success)
    assert outcome.result.get("decision") == "opted_in"

    enqueued = list(jobs._jobs.values())
    assert any(j.kind == "deploy.design" for j in enqueued)


async def test_review_deployment_choice_opt_out_skips_transition_no_method() -> None:
    project_id = uuid4()
    jobs, gates = _queue()
    ledger = LedgerViews.review(InMemoryLedgerRepository(None))

    handler = ReviewDeploymentChoiceHandler(
        ledger=ledger,
        gates=gates,
        jobs=jobs,
        projects=object(),
        clock=FixedClock(),
    )
    job = _make_job(project_id=project_id)
    await _park_and_answer(handler, jobs, gates, job, "local_only")
    outcome = await handler.handle(job)
    assert isinstance(outcome, Success)
    assert outcome.result.get("decision") == "declined"
    assert outcome.result.get("completion_mode") == "local"


def _project(project_id: UUID, config: dict[str, object]) -> ProjectRecord:
    return ProjectRecord(
        project_id=project_id,
        name="p1",
        repo_path=Path("/tmp"),
        phase=Phase.REVIEW,
        cycle=1,
        max_cycles=3,
        config=config,
        created_at=NOW,
        updated_at=NOW,
    )


async def _decline_locally(config: dict[str, object]):  # type: ignore[no-untyped-def]
    project_id = uuid4()
    projects = _holding(_project(project_id, config))
    jobs, gates = _queue()
    handler = ReviewDeploymentChoiceHandler(
        ledger=LedgerViews.review(InMemoryLedgerRepository(None)),
        gates=gates,
        jobs=jobs,
        projects=projects,
        clock=FixedClock(),
    )
    job = _make_job(project_id=project_id)
    await _park_and_answer(handler, jobs, gates, job, "local_only")
    return await handler.handle(job), projects, jobs


@pytest.mark.parametrize("mode", ["interview", "auto"])
async def test_a_project_that_publishes_hands_off_to_review_publish_instead_of_finishing(
    mode: str,
) -> None:
    outcome, projects, jobs = await _decline_locally({"publish": {"mode": mode}})

    assert isinstance(outcome, Success)
    assert outcome.result == {"decision": "declined", "completion_mode": "local_then_publish"}
    assert projects.transition_drafts == []  # not DONE until the work has been published
    (queued,) = [j for j in jobs._jobs.values() if j.kind == "review.publish"]
    assert queued.phase is Phase.REVIEW


@pytest.mark.parametrize("config", [{}, {"publish": {"mode": "off"}}])
async def test_a_project_that_does_not_publish_finishes_locally_exactly_as_before(
    config: dict[str, object],
) -> None:
    outcome, projects, jobs = await _decline_locally(config)

    assert isinstance(outcome, Success)
    assert outcome.result == {"decision": "declined", "completion_mode": "local"}
    (record,) = await projects.list_all()
    assert record.phase is Phase.DONE
    assert not [j for j in jobs._jobs.values() if j.kind == "review.publish"]


async def test_publish_settings_that_are_not_valid_fail_instead_of_silently_finishing() -> None:
    outcome, projects, _jobs = await _decline_locally({"publish": {"mode": "sometimes"}})

    assert isinstance(outcome, Failure)
    assert outcome.failure_class is FailureClass.VIBEY and "publish.mode" in outcome.detail
    assert projects.transition_drafts == []


class _GoneToReaders(InMemoryProjectRepository):
    """A project removed between the answer and the publish lookup: reads find nothing."""

    async def get(self, project_id: UUID) -> ProjectRecord | None:
        return None


async def test_a_project_that_has_gone_finishes_locally() -> None:
    project_id = uuid4()
    jobs, gates = _queue()
    row = _project(project_id, {"publish": {"mode": "auto"}})
    handler = ReviewDeploymentChoiceHandler(
        ledger=LedgerViews.review(InMemoryLedgerRepository(None)),
        gates=gates,
        jobs=jobs,
        projects=_GoneToReaders(stored=(row,)),
        clock=FixedClock(),
    )
    job = _make_job(project_id=project_id)
    await _park_and_answer(handler, jobs, gates, job, "local_only")
    outcome = await handler.handle(job)
    assert isinstance(outcome, Success) and outcome.result["completion_mode"] == "local"


def _skipping(config: dict[str, object]) -> ProjectRecord:
    return ProjectRecord(
        project_id=uuid4(),
        name="p1",
        repo_path=Path("/tmp"),
        phase=Phase.REVIEW,
        cycle=1,
        max_cycles=5,
        config=config,
        created_at=NOW,
        updated_at=NOW,
    )


def _wired(
    project: ProjectRecord,
) -> tuple[
    ReviewDeploymentChoiceHandler,
    FakeJobRepository,
    FakeHumanGateRepository,
    InMemoryLedgerRepository,
    InMemoryProjectRepository,
]:
    jobs, gates = _queue()
    history = InMemoryLedgerRepository(None)
    projects = _holding(project)
    handler = ReviewDeploymentChoiceHandler(
        ledger=LedgerViews.review(history),
        gates=gates,
        jobs=jobs,
        projects=projects,
        clock=FixedClock(),
    )
    return handler, jobs, gates, history, projects


async def test_a_project_that_skips_deployment_finishes_without_asking() -> None:
    project = _skipping({"deploy": {"skip": True}})
    handler, jobs, gates, history, projects = _wired(project)

    outcome = await handler.handle(_make_job(project_id=project.project_id))

    assert isinstance(outcome, Success)
    assert outcome.result == {"decision": "declined", "completion_mode": "local"}
    assert gates.raised == []
    assert [(event.kind, dict(event.payload)) for event in history.events] == [
        (EventKind.DEPLOYMENT_DECLINED, {"choice": "local_only", "source": "deploy.skip"})
    ]
    assert await _phase(projects, project.project_id) is Phase.DONE
    assert list(jobs._jobs.values()) == []


async def test_skipping_deployment_still_publishes_first() -> None:
    project = _skipping({"deploy": {"skip": True}, "publish": {"mode": "auto"}})
    handler, jobs, gates, _history, projects = _wired(project)

    outcome = await handler.handle(_make_job(project_id=project.project_id))

    assert isinstance(outcome, Success)
    assert outcome.result["completion_mode"] == "local_then_publish"
    assert gates.raised == []
    assert [job.kind for job in jobs._jobs.values()] == ["review.publish"]
    assert await _phase(projects, project.project_id) is Phase.REVIEW


@pytest.mark.parametrize("table", [{}, {"skip": False}, {"enabled": False}])
async def test_without_skip_the_person_is_still_asked(table: dict[str, object]) -> None:
    project = _skipping({"deploy": table})
    handler, _jobs, _gates, history, _projects = _wired(project)

    assert isinstance(await handler.handle(_make_job(project_id=project.project_id)), Park)
    assert history.events == ()


async def test_a_question_already_asked_is_still_the_persons_to_answer() -> None:
    project = _skipping({})
    handler, jobs, gates, history, projects = _wired(project)
    job = _make_job(project_id=project.project_id)
    await _park_and_answer(handler, jobs, gates, job, "deploy")
    stored = await projects.get(project.project_id)
    assert stored is not None
    projects.write(replace(stored, config={"deploy": {"skip": True}}))

    outcome = await handler.handle(job)

    assert isinstance(outcome, Success)
    assert outcome.result["decision"] == "opted_in"
    assert EventKind.DEPLOYMENT_DECLINED not in [event.kind for event in history.events]


async def test_a_deploy_table_that_cannot_be_read_fails_rather_than_guesses() -> None:
    project = _skipping({"deploy": {"skip": "yes"}})
    handler, _jobs, gates, history, _projects = _wired(project)

    outcome = await handler.handle(_make_job(project_id=project.project_id))

    assert isinstance(outcome, Failure)
    assert "[deploy]" in outcome.detail
    assert gates.raised == [] and history.events == ()
