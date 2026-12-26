# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID, uuid4

import pytest

from tests.fakes.design import InMemoryDesignSpecRepository
from tests.fakes.ledger import LedgerViews
from tests.fakes.ledger_repository import InMemoryLedgerRepository
from tests.fakes.projects import InMemoryProjectRepository
from tests.fakes.queue import FakeJobRepository
from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.contracts.project_record import ProjectRecord
from vibey.application.engine.models.success import Success
from vibey.application.engine.services.interfaces.clock_interface import ClockInterface
from vibey.application.engine.services.review_triage_handler import ReviewTriageHandler
from vibey.domain.engine.models.acceptance_criterion import AcceptanceCriterion
from vibey.domain.engine.models.effort import Effort
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.job_state import JobState
from vibey.domain.engine.models.ledger_event import LedgerEvent
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.provenance import Provenance
from vibey.domain.engine.services.design_spec import DesignSpec

NOW = datetime(2026, 8, 15, tzinfo=UTC)


class FixedClock(ClockInterface):
    def now(self) -> datetime:
        return NOW


def _make_spec() -> DesignSpec:
    return DesignSpec(
        objective="Notes app",
        constraints=(),
        non_goals=(),
        criteria=(
            AcceptanceCriterion(
                criterion_id="AC-1",
                given="blank",
                when="save",
                then="saved",
                fit="row count 1",
            ),
        ),
        nfrs=(),
        walking_skeleton="skeleton",
    )


def _make_event(
    kind: EventKind,
    payload: dict[str, object],
    *,
    project_id: UUID,
    seq: int = 1,
) -> LedgerEvent:
    return LedgerEvent(
        event_id=uuid4(),
        project_id=project_id,
        cycle=1,
        phase=Phase.REVIEW,
        seq=seq,
        kind=kind,
        engine_id=EngineId.CLAUDELOOP,
        job_id=uuid4(),
        causation_id=None,
        correlation_id=uuid4(),
        provenance=Provenance.TRUSTED,
        produced_at=NOW,
        payload=payload,
        digest="abc",
    )


def _make_job(
    *,
    project_id: UUID,
    cycle: int = 1,
    kind: str = "review.triage",
    payload: dict[str, object] | None = None,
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
        payload=payload or {},
        requirement={"effort": Effort.HIGH.name.lower()},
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


async def _handler(
    project_id: UUID,
    events: Sequence[LedgerEvent],
    jobs: FakeJobRepository,
    projects: InMemoryProjectRepository,
) -> ReviewTriageHandler:
    specs = InMemoryDesignSpecRepository()
    await specs.save(project_id, 1, _make_spec())
    return ReviewTriageHandler(
        ledger=LedgerViews.review(InMemoryLedgerRepository((project_id,), stored=events)),
        specs=specs,
        jobs=jobs,
        clock=FixedClock(),
        projects=projects,
    )


async def test_review_loopback_fast_build_increments_cycle() -> None:
    project_id = uuid4()
    proj = ProjectRecord(
        project_id=project_id,
        name="test-proj",
        repo_path=Path("/tmp/repo"),
        phase=Phase.REVIEW,
        cycle=1,
        max_cycles=5,
        config={},
        created_at=NOW,
        updated_at=NOW,
    )
    events = (
        _make_event(
            EventKind.FINDING_RAISED,
            {
                "finding_id": "f-clear",
                "text": "Trim note title whitespace on save action.",
            },
            project_id=project_id,
            seq=1,
        ),
    )
    jobs = FakeJobRepository()
    projects = InMemoryProjectRepository(stored=(proj,))
    handler = await _handler(project_id, events, jobs, projects)

    job = _make_job(project_id=project_id, cycle=1)
    outcome = await handler.handle(job)
    assert isinstance(outcome, Success)
    assert outcome.result.get("next_phase") == Phase.BUILD.value

    # Project was transitioned to BUILD with cycle 2
    assert len(projects.transition_drafts) == 1
    moved = await projects.get(project_id)
    assert moved is not None
    assert (moved.phase, moved.cycle) == (Phase.BUILD, 2)

    # Enqueued build job is for cycle 2
    enqueued = [record for record, _ in jobs.rows()]
    build_job = next(j for j in enqueued if j.kind == "build.plan")
    assert build_job.cycle == 2


async def test_review_loopback_strict_mode_routes_to_design() -> None:
    project_id = uuid4()
    proj = ProjectRecord(
        project_id=project_id,
        name="test-proj",
        repo_path=Path("/tmp/repo"),
        phase=Phase.REVIEW,
        cycle=1,
        max_cycles=5,
        config={"strict_loopback": True},
        created_at=NOW,
        updated_at=NOW,
    )
    events = (
        _make_event(
            EventKind.FINDING_RAISED,
            {
                "finding_id": "f-clear",
                "text": "Trim note title whitespace on save action.",
            },
            project_id=project_id,
            seq=1,
        ),
    )
    jobs = FakeJobRepository()
    projects = InMemoryProjectRepository(stored=(proj,))
    handler = await _handler(project_id, events, jobs, projects)

    job = _make_job(project_id=project_id, cycle=1, payload={"strict_loopback": True})
    outcome = await handler.handle(job)
    assert isinstance(outcome, Success)
    assert outcome.result.get("next_phase") == Phase.DESIGN.value

    # Project transitioned to DESIGN with cycle 2
    moved = await projects.get(project_id)
    assert moved is not None
    assert (moved.phase, moved.cycle) == (Phase.DESIGN, 2)

    # Enqueued design job is for cycle 2
    enqueued = [record for record, _ in jobs.rows()]
    design_job = next(j for j in enqueued if j.kind == "design.interview")
    assert design_job.cycle == 2


async def test_triage_loopback_transition_is_refused_from_the_wrong_phase() -> None:
    project_id = uuid4()
    proj = ProjectRecord(
        project_id=project_id,
        name="test-proj",
        repo_path=Path("/tmp/repo"),
        phase=Phase.INTAKE,
        cycle=1,
        max_cycles=5,
        config={},
        created_at=NOW,
        updated_at=NOW,
    )
    finding = {"finding_id": "f1", "text": "Trim title."}
    events = (_make_event(EventKind.FINDING_RAISED, finding, project_id=project_id),)
    jobs = FakeJobRepository()
    handler = await _handler(project_id, events, jobs, InMemoryProjectRepository(stored=(proj,)))

    with pytest.raises(ValueError, match="not in expected phase 'review'"):
        await handler.handle(_make_job(project_id=project_id))

    assert jobs.rows() == ()
