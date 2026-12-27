# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

import pytest

from tests.application.fakes import FakeJobRepository
from tests.fakes.design import InMemoryDesignSpecRepository
from tests.fakes.engines import FakeEngineHealthRepository, FakeRotationCursorRepository
from tests.fakes.ledger import LedgerViews
from tests.fakes.ledger_repository import InMemoryLedgerRepository
from tests.fakes.projects import InMemoryProjectRepository
from tests.fakes.review import InMemoryReviewArtifactWriter, ScriptedAutomatedReviewRunner
from vibey.application.engine.contracts.engine_health_record import EngineHealthRecord
from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.contracts.preflight_result import PreflightResult
from vibey.application.engine.contracts.project_record import ProjectRecord
from vibey.application.engine.services.engine_health_service import EngineHealthService
from vibey.application.engine.services.engine_selector import EngineSelector
from vibey.application.engine.services.interfaces.clock_interface import ClockInterface
from vibey.application.engine.services.review_demo_handler import ReviewDemoHandler
from vibey.domain.engine.models.acceptance_criterion import AcceptanceCriterion
from vibey.domain.engine.models.available import Available
from vibey.domain.engine.models.circuit_state import CircuitState
from vibey.domain.engine.models.effort import Effort
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.job_state import JobState
from vibey.domain.engine.models.ledger_event import LedgerEvent
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.provenance import Provenance
from vibey.domain.engine.models.unrecognized_circuit_state import UnrecognizedCircuitState
from vibey.domain.engine.models.unrecognized_engine_id import UnrecognizedEngineId
from vibey.domain.engine.models.unrecognized_phase import UnrecognizedPhase
from vibey.domain.engine.services.design_spec import DesignSpec

NOW = datetime(2026, 9, 18, 12, 0, tzinfo=UTC)


class FixedClock(ClockInterface):
    def now(self) -> datetime:
        return NOW


@pytest.mark.asyncio
async def test_engine_health_service_preserves_unrecognized_circuits() -> None:
    project_id = uuid4()
    unknown_circuit_record = EngineHealthRecord(
        project_id=project_id,
        engine_id=EngineId.CLAUDELOOP,
        installed=True,
        version="1.0",
        conformance_ok=True,
        conformance_at=NOW,
        auth_ok_at=NOW,
        circuit=UnrecognizedCircuitState("quantum_circuit"),
        capacity_state=None,
        resets_at=None,
        probe_next_at=None,
        probe_attempt=0,
        consecutive_fail=0,
        ewma_failure=0.0,
        cost_usd_cycle=0.0,
        selected_count=0,
    )
    repo = FakeEngineHealthRepository([unknown_circuit_record])
    service = EngineHealthService(repo)  # type: ignore[arg-type]

    preflight = PreflightResult(installed=True, version="1.0", auth_ok=True)

    # 1. record_preflight returns record unmodified (line 108)
    res1 = await service.record_preflight(project_id, EngineId.CLAUDELOOP, preflight)
    assert res1 == unknown_circuit_record

    # 2. update_from_preflight returns record unmodified (line 141)
    res2 = await service.update_from_preflight(
        project_id, EngineId.CLAUDELOOP, preflight, conformance_ok=True
    )
    assert res2 == unknown_circuit_record

    # 3. record_capacity_rejection returns record unmodified (line 176)
    res3 = await service.record_capacity_rejection(project_id, EngineId.CLAUDELOOP, Available())
    assert res3 == unknown_circuit_record

    # 4. record_selection returns record unmodified
    res4 = await service.record_selection(project_id, EngineId.CLAUDELOOP)
    assert res4 == unknown_circuit_record

    # 5. spend and failures never rewrite a row owned by a newer circuit model.
    res5 = await service.record_spend(project_id, EngineId.CLAUDELOOP, 0.1)
    assert res5 == unknown_circuit_record

    res6 = await service.record_failure(project_id, EngineId.CLAUDELOOP)
    assert res6 == unknown_circuit_record

    # 6. record_success returns record unmodified
    res7 = await service.record_success(project_id, EngineId.CLAUDELOOP)
    assert res7 == unknown_circuit_record


@pytest.mark.asyncio
async def test_engine_selector_skips_unrecognized_engines_and_circuits() -> None:
    from vibey.domain.engine.models.job_requirement import JobRequirement
    from vibey.infrastructure.engine.services.claudeloop_local_descriptors import (
        ClaudeloopLocalDescriptors,
    )

    project_id = uuid4()
    # 1. Unknown engine record (line 122)
    unknown_engine_record = EngineHealthRecord(
        project_id=project_id,
        engine_id=UnrecognizedEngineId("unknown-engine"),
        installed=True,
        version="1.0",
        conformance_ok=True,
        conformance_at=NOW,
        auth_ok_at=NOW,
        circuit=CircuitState.CLOSED,
        capacity_state=None,
        resets_at=None,
        probe_next_at=None,
        probe_attempt=0,
        consecutive_fail=0,
        ewma_failure=0.0,
        cost_usd_cycle=0.0,
        selected_count=0,
    )
    # 2. Known engine but unrecognized circuit state (line 128)
    unknown_circuit_record = EngineHealthRecord(
        project_id=project_id,
        engine_id=EngineId.CODEXLOOP,
        installed=True,
        version="1.0",
        conformance_ok=True,
        conformance_at=NOW,
        auth_ok_at=NOW,
        circuit=UnrecognizedCircuitState("quantum_circuit"),
        capacity_state=None,
        resets_at=None,
        probe_next_at=None,
        probe_attempt=0,
        consecutive_fail=0,
        ewma_failure=0.0,
        cost_usd_cycle=0.0,
        selected_count=0,
    )
    # 3. Valid known engine record
    fresh_auth = datetime.now(UTC)
    valid_record = EngineHealthRecord(
        project_id=project_id,
        engine_id=EngineId.CLAUDELOOP,
        installed=True,
        version="1.0",
        conformance_ok=True,
        conformance_at=NOW,
        auth_ok_at=fresh_auth,
        circuit=CircuitState.CLOSED,
        capacity_state=None,
        resets_at=None,
        probe_next_at=None,
        probe_attempt=0,
        consecutive_fail=0,
        ewma_failure=0.0,
        cost_usd_cycle=0.0,
        selected_count=0,
    )

    repo = FakeEngineHealthRepository([unknown_engine_record, unknown_circuit_record, valid_record])
    service = EngineHealthService(repo)  # type: ignore[arg-type]

    selector = EngineSelector(
        health_service=service,
        cursor_repository=FakeRotationCursorRepository(),
        descriptors=ClaudeloopLocalDescriptors.by_engine_id(),
    )

    selected, _ = await selector.select_engine(project_id, JobRequirement(effort=Effort.LOW))
    assert selected == EngineId.CLAUDELOOP


@pytest.mark.asyncio
async def test_review_demo_handler_skips_uninterpretable_events(tmp_path: Path) -> None:
    from vibey.application.engine.models.success import Success

    spec = DesignSpec(
        objective="Deliver notes app",
        constraints=(),
        non_goals=(),
        criteria=(
            AcceptanceCriterion(
                criterion_id="AC-1",
                given="blank note",
                when="create clicked",
                then="note created",
                fit="under 100ms",
            ),
        ),
        nfrs=(),
        walking_skeleton="walking skeleton",
    )

    job_project = uuid4()
    specs = InMemoryDesignSpecRepository()
    await specs.save(job_project, 1, spec)
    projects = InMemoryProjectRepository(
        stored=(
            ProjectRecord(
                project_id=job_project,
                name="test",
                repo_path=tmp_path,
                phase=Phase.REVIEW,
                cycle=1,
                max_cycles=3,
                config={},
                created_at=NOW,
                updated_at=NOW,
            ),
        )
    )
    events = [
        # Uninterpretable event
        LedgerEvent(
            event_id=uuid4(),
            project_id=job_project,
            cycle=1,
            phase=UnrecognizedPhase("future-phase"),
            seq=1,
            kind=EventKind.FINDING_RAISED,
            engine_id=None,
            job_id=uuid4(),
            causation_id=None,
            correlation_id=uuid4(),
            provenance=Provenance.AGENT,
            produced_at=NOW,
            payload={"finding_id": "f1", "text": "future finding"},
            digest="d1",
        ),
        # Interpretable event but empty finding_id
        LedgerEvent(
            event_id=uuid4(),
            project_id=job_project,
            cycle=1,
            phase=Phase.REVIEW,
            seq=2,
            kind=EventKind.QUESTION_ASKED,
            engine_id=None,
            job_id=uuid4(),
            causation_id=None,
            correlation_id=uuid4(),
            provenance=Provenance.AGENT,
            produced_at=NOW,
            payload={},
            digest="d2",
        ),
        # Automated finding raised and resolved
        LedgerEvent(
            event_id=uuid4(),
            project_id=job_project,
            cycle=1,
            phase=Phase.REVIEW,
            seq=3,
            kind=EventKind.FINDING_RAISED,
            engine_id=None,
            job_id=uuid4(),
            causation_id=None,
            correlation_id=uuid4(),
            provenance=Provenance.AGENT,
            produced_at=NOW,
            payload={"finding_id": "f2", "automated": True},
            digest="d3",
        ),
        LedgerEvent(
            event_id=uuid4(),
            project_id=job_project,
            cycle=1,
            phase=Phase.REVIEW,
            seq=4,
            kind=EventKind.FINDING_RESOLVED,
            engine_id=None,
            job_id=uuid4(),
            causation_id=None,
            correlation_id=uuid4(),
            provenance=Provenance.AGENT,
            produced_at=NOW,
            payload={"finding_id": "f2"},
            digest="d4",
        ),
        # Automated finding raised but NOT resolved (will be superseded)
        LedgerEvent(
            event_id=uuid4(),
            project_id=job_project,
            cycle=1,
            phase=Phase.REVIEW,
            seq=5,
            kind=EventKind.FINDING_RAISED,
            engine_id=None,
            job_id=uuid4(),
            causation_id=None,
            correlation_id=uuid4(),
            provenance=Provenance.AGENT,
            produced_at=NOW,
            payload={"finding_id": "f3", "automated": True},
            digest="d5",
        ),
    ]
    ledger = InMemoryLedgerRepository((job_project,), stored=events)
    handler = ReviewDemoHandler(
        specs=specs,
        ledger=LedgerViews.review(ledger),
        artifacts=InMemoryReviewArtifactWriter(projects),
        jobs=FakeJobRepository(),
        clock=FixedClock(),
        automated_reviewer=ScriptedAutomatedReviewRunner(),
    )

    job = JobRecord(
        id=uuid4(),
        project_id=job_project,
        cycle=1,
        phase=Phase.REVIEW,
        kind="review.demo",
        state=JobState.READY,
        priority=0,
        work_item_id=None,
        payload={},
        requirement={"effort": Effort.HIGH.name.lower()},
        idempotency_key=f"key-{uuid4()}",
        attempts=0,
        max_attempts=3,
        run_after=NOW,
        lease_owner=None,
        lease_expires_at=None,
        assigned_engine=None,
        last_error=None,
        created_at=NOW,
        updated_at=NOW,
    )
    outcome = await handler.handle(job)
    assert isinstance(outcome, Success)
    assert any(
        event.kind is EventKind.FINDING_RESOLVED and event.payload["finding_id"] == "f3"
        for event in ledger.events[len(events) :]
    )


@pytest.mark.asyncio
async def test_enqueue_design_interview_transitions_and_rejects_wrong_phase() -> None:
    from vibey.application.engine.services.project_kickoff import ProjectKickoff
    from vibey.domain.engine.models.unknown_project import UnknownProject
    from vibey.domain.engine.models.wrong_phase import WrongPhase

    store = InMemoryProjectRepository()
    jobs = FakeJobRepository()
    pid = uuid4()

    # 1. Unknown project
    with pytest.raises(UnknownProject):
        await ProjectKickoff.enqueue_design_interview(projects=store, jobs=jobs, project_id=pid)

    # 2. Project in INTAKE transitions to DESIGN
    proj = ProjectRecord(
        project_id=pid,
        name="test",
        repo_path=Path("/tmp"),
        phase=Phase.INTAKE,
        cycle=1,
        max_cycles=3,
        config={},
        created_at=NOW,
        updated_at=NOW,
    )
    store.write(proj)
    job_id = await ProjectKickoff.enqueue_design_interview(
        projects=store, jobs=jobs, project_id=pid
    )
    assert job_id is not None
    moved = await store.get(pid)
    assert moved is not None and moved.phase == Phase.DESIGN

    # 3. Project already in DESIGN
    job_id2 = await ProjectKickoff.enqueue_design_interview(
        projects=store, jobs=jobs, project_id=pid
    )
    assert job_id2 is not None

    # 4. Project in unrecognized phase raises WrongPhase
    store.write(
        ProjectRecord(
            project_id=pid,
            name="test",
            repo_path=Path("/tmp"),
            phase=UnrecognizedPhase("future-phase"),
            cycle=1,
            max_cycles=3,
            config={},
            created_at=NOW,
            updated_at=NOW,
        )
    )
    with pytest.raises(WrongPhase):
        await ProjectKickoff.enqueue_design_interview(projects=store, jobs=jobs, project_id=pid)
