# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID, uuid4

import pytest

from tests.application.fakes import FakeJobRepository, make_job
from tests.fakes.build import (
    InMemoryIntegrationBranch,
    InMemoryIntegrationLock,
    InMemoryWorktrees,
    ScriptedCheckoutServices,
    ScriptedCheckoutSetup,
    ScriptedGateRunner,
)
from tests.fakes.ledger import LedgerViews
from tests.fakes.ledger_repository import InMemoryLedgerRepository
from tests.fakes.projects import InMemoryProjectRepository
from vibey.application.engine.contracts.project_record import ProjectRecord
from vibey.application.engine.models.defer import Defer
from vibey.application.engine.models.failure import Failure
from vibey.application.engine.models.gate_result import GateResult
from vibey.application.engine.models.merge_outcome import MergeOutcome
from vibey.application.engine.models.park import Park
from vibey.application.engine.models.success import Success
from vibey.application.engine.services.build_integrate_handler import BuildIntegrateHandler
from vibey.domain.engine.models.declared_runner import DeclaredRunner
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.failure_class import FailureClass
from vibey.domain.engine.models.foreign_branch_refused import ForeignBranchRefused
from vibey.domain.engine.models.gate_run import GateRun
from vibey.domain.engine.models.item_evidence import ItemEvidence
from vibey.domain.engine.models.job_state import JobState
from vibey.domain.engine.models.ledger_event import LedgerEvent
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.provenance import Provenance
from vibey.domain.engine.services.job import Job
from vibey.domain.engine.services.ledger import Ledger


class FixedClock:
    def now(self) -> datetime:
        return datetime(2026, 8, 14, tzinfo=UTC)


def _projects(project_id: UUID, phase: Phase) -> InMemoryProjectRepository:
    now = FixedClock().now()
    record = ProjectRecord(project_id, "p", Path("."), phase, 1, 3, {}, now, now)
    return InMemoryProjectRepository(stored=[record])


def _echoing(*commands: str) -> ScriptedGateRunner:
    """Gates that pass, each saying which command it was."""
    return ScriptedGateRunner(
        {tuple(c.split()): GateResult(0, f"{c}: 3 passed", "") for c in commands}
    )


def _job(**overrides: object):  # type: ignore[no-untyped-def]
    job = replace(
        make_job(uuid4()),
        kind="build.integrate",
        work_item_id="item-1",
        payload={"verification": {"commands": ("true",), "criteria_checked": ("AC-1",)}},
    )
    return replace(job, **overrides) if overrides else job


async def test_successful_integrate_merges_and_runs_gates(tmp_path: Path) -> None:
    integration = InMemoryIntegrationBranch(tmp_path, default=MergeOutcome(ok=True, detail=""))
    gates = ScriptedGateRunner()
    handler = BuildIntegrateHandler(
        integration=integration,
        gates=gates,
        ledger=LedgerViews.build(InMemoryLedgerRepository(None)),
        jobs=FakeJobRepository(),
        clock=FixedClock(),
        ledger_reader=_EventReader([]),  # type: ignore[arg-type]
    )

    outcome = await handler.handle(_job())

    assert isinstance(outcome, Success)
    assert outcome.result == {"work_item_id": "item-1"}
    assert integration.merged == ["item-1"]
    assert gates.argvs == [("true",)]


async def test_a_foreign_branch_parks_for_a_person_at_once_and_merges_nothing(
    tmp_path: Path,
) -> None:
    """No retry changes whose a branch is: the job parks with the precise reason instead of
    burning its attempts, and nothing is merged, gated, or recorded as a finding."""
    gates = ScriptedGateRunner()
    ledger = InMemoryLedgerRepository(None)
    jobs = FakeJobRepository()
    handler = BuildIntegrateHandler(
        integration=InMemoryIntegrationBranch(
            tmp_path, refuse=ForeignBranchRefused("vibey/x/1/item-1", "p", "it records project q")
        ),
        gates=gates,
        ledger=LedgerViews.build(ledger),
        jobs=jobs,
        clock=FixedClock(),
        ledger_reader=_EventReader([]),  # type: ignore[arg-type]
    )

    outcome = await handler.handle(_job())

    assert isinstance(outcome, Park)
    assert outcome.request.kind == Job.FOREIGN_BRANCH_GATE_KIND
    assert "refusing branch 'vibey/x/1/item-1'" in outcome.request.prompt
    assert "it records project q" in outcome.request.prompt
    assert gates.argvs == []
    assert not ledger.events
    assert jobs._jobs == {}


async def test_rejects_wrong_kind_and_missing_work_item_id(tmp_path: Path) -> None:
    integration = InMemoryIntegrationBranch(tmp_path, default=MergeOutcome(ok=True, detail=""))
    handler = BuildIntegrateHandler(
        integration=integration,
        gates=ScriptedGateRunner(),
        ledger=LedgerViews.build(InMemoryLedgerRepository(None)),
        jobs=FakeJobRepository(),
        clock=FixedClock(),
        ledger_reader=_EventReader([]),  # type: ignore[arg-type]
    )

    wrong_kind = replace(make_job(uuid4()), kind="build.verify")
    assert await handler.handle(wrong_kind) == Failure(
        FailureClass.VIBEY, "expected build.integrate job"
    )
    missing_item = replace(make_job(uuid4()), kind="build.integrate", work_item_id=None)
    assert await handler.handle(missing_item) == Failure(
        FailureClass.VIBEY, "build.integrate job is missing work_item_id"
    )


async def test_merge_conflict_raises_a_finding_and_repairs_without_failing_other_items(
    tmp_path: Path,
) -> None:
    integration = InMemoryIntegrationBranch(
        tmp_path, default=MergeOutcome(ok=False, detail="CONFLICT in src/foo.py")
    )
    ledger = InMemoryLedgerRepository(None)
    jobs = FakeJobRepository()
    handler = BuildIntegrateHandler(
        integration=integration,
        gates=ScriptedGateRunner(),
        ledger=LedgerViews.build(ledger),
        jobs=jobs,
        clock=FixedClock(),
        ledger_reader=_EventReader([]),  # type: ignore[arg-type]
    )

    job = _job()
    outcome = await handler.handle(job)

    assert isinstance(outcome, Defer)
    assert "repair enqueued" in outcome.detail

    assert len(ledger.events) == 1
    finding = ledger.events[0]
    assert finding.kind == "FindingRaised"
    assert finding.payload["severity"] == "high"
    assert "CONFLICT in src/foo.py" in str(finding.payload["text"])

    repair = await jobs.claim(job.project_id, owner="t", lease=timedelta(seconds=5))
    assert repair is not None
    assert repair.kind == "build.implement"
    assert repair.work_item_id == "item-1"
    assert repair.payload["base_ref"] == f"vibey/{job.project_id.hex[:8]}/1/integration"


async def test_gate_failure_after_merge_raises_a_finding_and_repairs(tmp_path: Path) -> None:
    integration = InMemoryIntegrationBranch(tmp_path, default=MergeOutcome(ok=True, detail=""))
    gates = ScriptedGateRunner(default=GateResult(1, "", "integration test failed"))
    ledger = InMemoryLedgerRepository(None)
    jobs = FakeJobRepository()
    handler = BuildIntegrateHandler(
        integration=integration,
        gates=gates,
        ledger=LedgerViews.build(ledger),
        jobs=jobs,
        clock=FixedClock(),
        ledger_reader=_EventReader([]),  # type: ignore[arg-type]
    )

    job = _job()
    outcome = await handler.handle(job)

    assert isinstance(outcome, Defer)
    assert len(ledger.events) == 1
    assert "gate failed after merging" in str(ledger.events[0].payload["text"])
    assert ledger.events[0].kind == "FindingRaised"

    repair = await jobs.claim(job.project_id, owner="t", lease=timedelta(seconds=5))
    assert repair is not None
    assert repair.kind == "build.implement"


async def test_last_integrate_transitions_to_review_and_enqueues_demo(tmp_path: Path) -> None:
    job = _job()
    jobs = FakeJobRepository()
    projects = _projects(job.project_id, Phase.BUILD)
    handler = BuildIntegrateHandler(
        integration=InMemoryIntegrationBranch(tmp_path, default=MergeOutcome(True, "")),
        gates=ScriptedGateRunner(),
        ledger=LedgerViews.build(InMemoryLedgerRepository(None)),
        jobs=jobs,
        clock=FixedClock(),
        ledger_reader=_EventReader([]),  # type: ignore[arg-type]
        projects=projects,
    )

    outcome = await handler.handle(job)

    assert isinstance(outcome, Success)
    assert (await projects.get(job.project_id)).phase is Phase.REVIEW
    demo_jobs = [j for j in jobs._jobs.values() if j.kind == "review.demo"]
    assert len(demo_jobs) == 1


async def test_integrate_with_unsettled_siblings_does_not_enter_review(tmp_path: Path) -> None:
    job = _job()
    sibling = replace(make_job(job.project_id), kind="build.implement")
    jobs = FakeJobRepository([sibling])
    projects = _projects(job.project_id, Phase.BUILD)
    handler = BuildIntegrateHandler(
        integration=InMemoryIntegrationBranch(tmp_path, default=MergeOutcome(True, "")),
        gates=ScriptedGateRunner(),
        ledger=LedgerViews.build(InMemoryLedgerRepository(None)),
        jobs=jobs,
        clock=FixedClock(),
        ledger_reader=_EventReader([]),  # type: ignore[arg-type]
        projects=projects,
    )

    outcome = await handler.handle(job)

    assert isinstance(outcome, Success)
    assert (await projects.get(job.project_id)).phase is Phase.BUILD
    assert not any(j.kind == "review.demo" for j in jobs._jobs.values())


async def test_integrate_review_bridge_tolerates_cas_miss(tmp_path: Path) -> None:
    """A replay whose transition already happened must still (idempotently)
    enqueue review.demo and settle as success -- never poison the job."""
    job = _job()
    jobs = FakeJobRepository()
    projects = _projects(job.project_id, Phase.REVIEW)
    handler = BuildIntegrateHandler(
        integration=InMemoryIntegrationBranch(tmp_path, default=MergeOutcome(True, "")),
        gates=ScriptedGateRunner(),
        ledger=LedgerViews.build(InMemoryLedgerRepository(None)),
        jobs=jobs,
        clock=FixedClock(),
        ledger_reader=_EventReader([]),  # type: ignore[arg-type]
        projects=projects,
    )

    outcome = await handler.handle(job)

    assert isinstance(outcome, Success)
    assert any(j.kind == "review.demo" for j in jobs._jobs.values())


# ── the integration lock ─────────────────────────────────────────────────────


async def test_lock_contention_defers_instead_of_merging(tmp_path: Path) -> None:

    integration = InMemoryIntegrationBranch(tmp_path, default=MergeOutcome(ok=True, detail=""))
    lock = InMemoryIntegrationLock()
    job = _job()
    lock.contend(job.project_id, job.cycle)
    handler = BuildIntegrateHandler(
        integration=integration,
        gates=ScriptedGateRunner(),
        ledger=LedgerViews.build(InMemoryLedgerRepository(None)),
        jobs=FakeJobRepository(),
        clock=FixedClock(),
        ledger_reader=_EventReader([]),  # type: ignore[arg-type]
        lock=lock,  # type: ignore[arg-type]
    )

    outcome = await handler.handle(job)

    assert isinstance(outcome, Defer)
    assert outcome.retry_at == FixedClock().now() + timedelta(seconds=30)
    assert "held by another worker" in outcome.detail
    assert integration.merged == []
    assert lock.acquired == [] and lock.released == []


async def test_lock_is_released_after_a_successful_merge(tmp_path: Path) -> None:
    integration = InMemoryIntegrationBranch(tmp_path, default=MergeOutcome(ok=True, detail=""))
    lock = InMemoryIntegrationLock()
    handler = BuildIntegrateHandler(
        integration=integration,
        gates=ScriptedGateRunner(),
        ledger=LedgerViews.build(InMemoryLedgerRepository(None)),
        jobs=FakeJobRepository(),
        clock=FixedClock(),
        ledger_reader=_EventReader([]),  # type: ignore[arg-type]
        lock=lock,  # type: ignore[arg-type]
    )

    outcome = await handler.handle(_job())

    assert isinstance(outcome, Success)
    assert len(lock.released) == 1 and lock.acquired == lock.released


async def test_lock_is_released_even_when_the_merge_conflicts(tmp_path: Path) -> None:
    integration = InMemoryIntegrationBranch(
        tmp_path, default=MergeOutcome(ok=False, detail="conflict in app.py")
    )
    lock = InMemoryIntegrationLock()
    handler = BuildIntegrateHandler(
        integration=integration,
        gates=ScriptedGateRunner(),
        ledger=LedgerViews.build(InMemoryLedgerRepository(None)),
        jobs=FakeJobRepository(),
        clock=FixedClock(),
        ledger_reader=_EventReader([]),  # type: ignore[arg-type]
        lock=lock,  # type: ignore[arg-type]
    )

    outcome = await handler.handle(_job())

    assert isinstance(outcome, Defer)
    assert len(lock.released) == 1 and lock.acquired == lock.released


async def test_kind_and_item_guards_never_touch_the_lock(tmp_path: Path) -> None:
    lock = InMemoryIntegrationLock()
    handler = BuildIntegrateHandler(
        integration=InMemoryIntegrationBranch(tmp_path, default=MergeOutcome(ok=True, detail="")),
        gates=ScriptedGateRunner(),
        ledger=LedgerViews.build(InMemoryLedgerRepository(None)),
        jobs=FakeJobRepository(),
        clock=FixedClock(),
        ledger_reader=_EventReader([]),  # type: ignore[arg-type]
        lock=lock,  # type: ignore[arg-type]
    )

    await handler.handle(replace(make_job(uuid4()), kind="build.verify"))
    await handler.handle(replace(make_job(uuid4()), kind="build.integrate", work_item_id=None))

    assert lock.acquired == []


async def test_success_resolves_this_items_open_integrate_findings(tmp_path: Path) -> None:
    """Caught live: 39 stale conflict findings sent an accepted review
    straight back to BUILD long after the conflicts were repaired."""
    from uuid import uuid4 as _uuid4

    from vibey.domain.engine.models.event_kind import EventKind
    from vibey.domain.engine.models.ledger_event import LedgerEvent
    from vibey.domain.engine.models.phase import Phase as _Phase
    from vibey.domain.engine.models.provenance import Provenance
    from vibey.domain.engine.services.ledger import Ledger

    def _event(kind: EventKind, finding_id: str, cycle: int = 1) -> LedgerEvent:
        payload: dict[str, object] = {"finding_id": finding_id}
        return LedgerEvent(
            event_id=_uuid4(),
            project_id=_uuid4(),
            cycle=cycle,
            phase=_Phase.BUILD,
            seq=1,
            kind=kind,
            engine_id=None,
            job_id=None,
            causation_id=None,
            correlation_id=_uuid4(),
            provenance=Provenance.AGENT,
            produced_at=datetime(2026, 8, 19, tzinfo=UTC),
            payload=payload,
            digest=Ledger.digest_event(payload),
        )

    class _Reader:
        def __init__(self, events):  # type: ignore[no-untyped-def]
            self._events = events

        async def all_for_project(self, project_id):  # type: ignore[no-untyped-def]
            return tuple(self._events)

    job = _job()
    events = [
        _event(EventKind.FINDING_RAISED, "f_integrate_item-1_11111111"),
        _event(EventKind.FINDING_RAISED, "f_integrate_item-1_22222222"),
        _event(EventKind.FINDING_RESOLVED, "f_integrate_item-1_11111111"),
        _event(EventKind.FINDING_RAISED, "f_integrate_other_33333333"),
        _event(EventKind.FINDING_RAISED, "f_integrate_item-1_44444444", cycle=2),
        _event(EventKind.DECISION_RECORDED, "f_integrate_item-1_55555555"),
    ]
    ledger = InMemoryLedgerRepository(None)
    handler = BuildIntegrateHandler(
        integration=InMemoryIntegrationBranch(tmp_path, default=MergeOutcome(ok=True, detail="")),
        gates=ScriptedGateRunner(),
        ledger=LedgerViews.build(ledger),
        jobs=FakeJobRepository(),
        clock=FixedClock(),
        ledger_reader=_Reader(events),  # type: ignore[arg-type]
    )

    outcome = await handler.handle(job)

    assert isinstance(outcome, Success)
    resolutions = [e for e in ledger.events if e.kind == "FindingResolved"]
    assert [e.payload["finding_id"] for e in resolutions] == ["f_integrate_item-1_22222222"]
    assert "integrates cleanly" in str(resolutions[0].payload["resolution"])


# ── the bounded integrate repair loop ────────────────────────────────────────


def _integrate_finding(kind, finding_id: str, cycle: int = 1):  # type: ignore[no-untyped-def]
    from uuid import uuid4 as _uuid4

    from vibey.domain.engine.models.ledger_event import LedgerEvent
    from vibey.domain.engine.models.phase import Phase as _Phase
    from vibey.domain.engine.models.provenance import Provenance
    from vibey.domain.engine.services.ledger import Ledger

    payload: dict[str, object] = {"finding_id": finding_id}
    return LedgerEvent(
        event_id=_uuid4(),
        project_id=_uuid4(),
        cycle=cycle,
        phase=_Phase.BUILD,
        seq=1,
        kind=kind,
        engine_id=None,
        job_id=None,
        causation_id=None,
        correlation_id=_uuid4(),
        provenance=Provenance.AGENT,
        produced_at=datetime(2026, 8, 19, tzinfo=UTC),
        payload=payload,
        digest=Ledger.digest_event(payload),
    )


class _EventReader:
    def __init__(self, events):  # type: ignore[no-untyped-def]
        self._events = events

    async def all_for_project(self, project_id):  # type: ignore[no-untyped-def]
        return tuple(self._events)


def _repairing_handler(tmp_path: Path, *, merge_ok: bool, events, jobs=None, ledger=None):  # type: ignore[no-untyped-def]
    return BuildIntegrateHandler(
        integration=InMemoryIntegrationBranch(
            tmp_path, default=MergeOutcome(ok=merge_ok, detail="conflict in greet.py")
        ),
        gates=ScriptedGateRunner(),
        ledger=LedgerViews.build(ledger if ledger is not None else InMemoryLedgerRepository(None)),
        jobs=jobs if jobs is not None else FakeJobRepository(),
        clock=FixedClock(),
        ledger_reader=_EventReader(events),  # type: ignore[arg-type]
    )


async def test_merge_conflict_spawns_one_instructed_repair_and_defers(tmp_path: Path) -> None:
    """The repair session works on the item branch, where nothing looks
    wrong -- without explicit merge instructions it cannot fix a conflict
    that only exists against integration. Caught live as an unbounded
    storm of paid sessions."""

    ledger = InMemoryLedgerRepository(None)
    jobs = FakeJobRepository()
    handler = _repairing_handler(tmp_path, merge_ok=False, events=[], jobs=jobs, ledger=ledger)

    job = _job()
    outcome = await handler.handle(job)

    assert isinstance(outcome, Defer)
    assert "repair enqueued" in outcome.detail
    (raised,) = [e for e in ledger.events if e.kind == "FindingRaised"]
    finding_id = str(raised.payload["finding_id"])
    repair = next(iter(jobs._jobs.values()))
    assert repair.kind == "build.implement"
    assert repair.payload["repair_finding_id"] == finding_id
    detail = str(repair.payload["repair_detail"])
    assert f"git merge vibey/{job.project_id.hex[:8]}/1/integration" in detail
    assert "conflict in greet.py" in detail


async def test_integrate_failure_with_repair_in_flight_only_defers(tmp_path: Path) -> None:
    from vibey.domain.engine.models.event_kind import EventKind

    job = _job()
    events = [
        _integrate_finding(
            EventKind.FINDING_RAISED, "f_integrate_item-1_aaaa1111", cycle=job.cycle
        ),
        # Noise the scan must skip: wrong cycle, wrong item, non-finding kind.
        _integrate_finding(
            EventKind.FINDING_RAISED, "f_integrate_item-1_bbbb2222", cycle=job.cycle + 1
        ),
        _integrate_finding(EventKind.FINDING_RAISED, "f_verify_item-1_cccc3333", cycle=job.cycle),
        _integrate_finding(
            EventKind.DECISION_RECORDED, "f_integrate_item-1_dddd4444", cycle=job.cycle
        ),
    ]
    ledger = InMemoryLedgerRepository(None)
    jobs = FakeJobRepository()
    handler = _repairing_handler(tmp_path, merge_ok=False, events=events, jobs=jobs, ledger=ledger)

    outcome = await handler.handle(job)

    assert isinstance(outcome, Defer)
    assert "in flight" in outcome.detail
    assert not ledger.events
    assert jobs._jobs == {}


async def test_exhausted_integrate_repairs_park_for_a_human(tmp_path: Path) -> None:
    from vibey.application.engine.models.park import Park
    from vibey.domain.engine.models.event_kind import EventKind

    job = _job()
    history = []
    for index in range(3):
        fid = f"f_integrate_item-1_{index:08d}"
        history.append(_integrate_finding(EventKind.FINDING_RAISED, fid, cycle=job.cycle))
        history.append(_integrate_finding(EventKind.FINDING_RESOLVED, fid, cycle=job.cycle))
    handler = _repairing_handler(tmp_path, merge_ok=False, events=history)

    outcome = await handler.handle(job)

    assert isinstance(outcome, Park)
    assert outcome.request.kind == "integrate_repair_exhausted"


async def test_post_merge_gate_failure_instructs_a_merge_and_a_fix(tmp_path: Path) -> None:

    jobs = FakeJobRepository()
    handler = BuildIntegrateHandler(
        integration=InMemoryIntegrationBranch(tmp_path, default=MergeOutcome(ok=True, detail="")),
        gates=ScriptedGateRunner(default=GateResult(1, "", "tests exploded")),
        ledger=LedgerViews.build(InMemoryLedgerRepository(None)),
        jobs=jobs,
        clock=FixedClock(),
        ledger_reader=_EventReader([]),  # type: ignore[arg-type]
    )

    outcome = await handler.handle(_job())

    assert isinstance(outcome, Defer)
    repair = next(iter(jobs._jobs.values()))
    detail = str(repair.payload["repair_detail"])
    assert "without weakening the checks" in detail
    assert "that merge was undone" in detail and "git merge" in detail


def test_an_integrate_cannot_be_built_without_a_ledger_reader(tmp_path: Path) -> None:
    """#1890: without one a redelivery raised a second finding and a second repair."""
    with pytest.raises(TypeError, match="ledger_reader"):
        BuildIntegrateHandler(  # type: ignore[call-arg]
            integration=InMemoryIntegrationBranch(tmp_path),
            gates=ScriptedGateRunner(),
            ledger=LedgerViews.build(InMemoryLedgerRepository(None)),
            jobs=FakeJobRepository(),
            clock=FixedClock(),
        )


async def test_a_repair_lost_to_a_dead_worker_is_enqueued_by_the_redelivery(
    tmp_path: Path,
) -> None:
    """The finding was recorded and the worker died before the repair was enqueued (#1890):
    deferring on "repair in flight" would then wait for a repair that does not exist."""
    job = _job()
    finding = replace(
        _integrate_finding(EventKind.FINDING_RAISED, "f_integrate_item-1_aaaa1111"),
        job_id=job.id,
    )
    jobs = FakeJobRepository()
    handler = _repairing_handler(tmp_path, merge_ok=False, events=[finding], jobs=jobs)

    for _ in range(2):
        outcome = await handler.handle(job)
        assert isinstance(outcome, Defer)

    (repair,) = jobs._jobs.values()
    assert repair.kind == "build.implement"
    assert repair.payload["repair_finding_id"] == "f_integrate_item-1_aaaa1111"
    assert "conflict in greet.py" in str(repair.payload["repair_detail"])


async def test_an_answered_gate_grants_integrate_repair_rounds_too(tmp_path: Path) -> None:
    from tests.application.fakes import FakeHumanGateRepository
    from vibey.application.engine.models.park import Park
    from vibey.domain.engine.models.event_kind import EventKind

    job = _job()
    history = []
    for index in range(3):
        fid = f"f_integrate_item-1_{index:08d}"
        history.append(_integrate_finding(EventKind.FINDING_RAISED, fid, cycle=job.cycle))
        history.append(_integrate_finding(EventKind.FINDING_RESOLVED, fid, cycle=job.cycle))

    gates = FakeHumanGateRepository()

    def _handler():  # type: ignore[no-untyped-def]
        return BuildIntegrateHandler(
            integration=InMemoryIntegrationBranch(
                tmp_path, default=MergeOutcome(ok=False, detail="conflict")
            ),
            gates=ScriptedGateRunner(),
            ledger=LedgerViews.build(InMemoryLedgerRepository(None)),
            jobs=FakeJobRepository(),
            clock=FixedClock(),
            ledger_reader=_EventReader(history),  # type: ignore[arg-type]
            human_gates=gates,  # type: ignore[arg-type]
        )

    parked = await _handler().handle(job)
    assert isinstance(parked, Park)
    assert '"max_rounds"' in parked.request.prompt

    gate = await gates.raise_gate(job.project_id, job.id, parked.request)
    await gates.answer(gate.gate_id, answer={"max_rounds": 6}, answered_by="operator")
    retried = await _handler().handle(job)
    assert isinstance(retried, Defer)
    assert "repair enqueued" in retried.detail

    # A grant at or below the burned rounds still parks.
    regate = await gates.raise_gate(job.project_id, job.id, parked.request)
    await gates.answer(regate.gate_id, answer={"max_rounds": 2}, answered_by="operator")
    still_parked = await _handler().handle(job)
    assert isinstance(still_parked, Park)


# ── the evidence REVIEW shows (sub-doctrine 10.f) ───────────────────────────


async def test_a_successful_integrate_records_exactly_what_its_gates_did(tmp_path: Path) -> None:
    from vibey.domain.engine.models.item_evidence import ItemEvidence
    from vibey.domain.engine.services.integration_evidence import IntegrationEvidence

    ledger = InMemoryLedgerRepository(None)
    handler = BuildIntegrateHandler(
        integration=InMemoryIntegrationBranch(tmp_path, default=MergeOutcome(ok=True, detail="")),
        gates=_echoing("pytest tests/", "ruff check ."),
        ledger=LedgerViews.build(ledger),
        jobs=FakeJobRepository(),
        clock=FixedClock(),
        ledger_reader=_EventReader([]),  # type: ignore[arg-type]
    )
    job = _job(payload={"verification": {"commands": ("pytest tests/", "ruff check .")}})

    outcome = await handler.handle(job)

    assert isinstance(outcome, Success)
    (artifact,) = [e for e in ledger.events if e.kind == "ArtifactProduced"]
    assert artifact.payload["artifact_type"] == IntegrationEvidence.GATE_RESULTS_ARTIFACT_TYPE
    item = ItemEvidence.from_payload(artifact.payload)
    assert item is not None
    assert item.work_item_id == "item-1"
    assert [(r.command, r.returncode) for r in item.runs] == [
        ("pytest tests/", 0),
        ("ruff check .", 0),
    ]
    assert "pytest tests/: 3 passed" in item.runs[0].output_tail


async def test_an_integrate_with_no_commands_records_the_item_unmeasured(tmp_path: Path) -> None:
    """No verification command is not a pass: REVIEW must be able to see the gap."""
    from vibey.domain.engine.models.item_evidence import ItemEvidence

    ledger = InMemoryLedgerRepository(None)
    gates = ScriptedGateRunner()
    handler = BuildIntegrateHandler(
        integration=InMemoryIntegrationBranch(tmp_path, default=MergeOutcome(ok=True, detail="")),
        gates=gates,
        ledger=LedgerViews.build(ledger),
        jobs=FakeJobRepository(),
        clock=FixedClock(),
        ledger_reader=_EventReader([]),  # type: ignore[arg-type]
    )

    outcome = await handler.handle(_job(payload={}))

    assert isinstance(outcome, Success)
    assert gates.argvs == []
    (artifact,) = [e for e in ledger.events if e.kind == "ArtifactProduced"]
    item = ItemEvidence.from_payload(artifact.payload)
    assert item is not None
    assert not item.measured


async def test_a_failing_gate_records_no_evidence(tmp_path: Path) -> None:
    """Only a clean integration is evidence; a failure is a finding and a repair."""
    ledger = InMemoryLedgerRepository(None)
    handler = BuildIntegrateHandler(
        integration=InMemoryIntegrationBranch(tmp_path, default=MergeOutcome(ok=True, detail="")),
        gates=ScriptedGateRunner(default=GateResult(1, "", "boom")),
        ledger=LedgerViews.build(ledger),
        jobs=FakeJobRepository(),
        clock=FixedClock(),
        ledger_reader=_EventReader([]),  # type: ignore[arg-type]
    )

    await handler.handle(_job())

    assert [e for e in ledger.events if e.kind == "ArtifactProduced"] == []


# ── retiring an integrated item's worktree (disk grew without bound) ────────


class _Worktrees:
    def __init__(self, *, fails: bool = False) -> None:
        self.removed: list[str] = []
        self._fails = fails

    async def remove(self, item_id: str) -> None:
        if self._fails:
            raise RuntimeError("worktree is locked")
        self.removed.append(item_id)


async def test_a_cleanly_integrated_items_worktree_is_retired(tmp_path: Path) -> None:
    """Every work item kept a full checkout forever; nothing ever removed one."""
    worktrees = _Worktrees()
    handler = BuildIntegrateHandler(
        integration=InMemoryIntegrationBranch(tmp_path, default=MergeOutcome(ok=True, detail="")),
        gates=ScriptedGateRunner(),
        ledger=LedgerViews.build(InMemoryLedgerRepository(None)),
        jobs=FakeJobRepository(),
        clock=FixedClock(),
        ledger_reader=_EventReader([]),  # type: ignore[arg-type]
        worktrees=worktrees,
    )

    outcome = await handler.handle(_job())

    assert isinstance(outcome, Success)
    assert worktrees.removed == ["item-1"]
    assert outcome.result == {"work_item_id": "item-1", "worktree_removed": True}


async def test_a_failed_integration_keeps_the_worktree_for_its_repair(tmp_path: Path) -> None:
    worktrees = _Worktrees()
    handler = BuildIntegrateHandler(
        integration=InMemoryIntegrationBranch(tmp_path, default=MergeOutcome(ok=False, detail="x")),
        gates=ScriptedGateRunner(),
        ledger=LedgerViews.build(InMemoryLedgerRepository(None)),
        jobs=FakeJobRepository(),
        clock=FixedClock(),
        ledger_reader=_EventReader([]),  # type: ignore[arg-type]
        worktrees=worktrees,
    )

    await handler.handle(_job())

    assert worktrees.removed == []


async def test_a_worktree_that_cannot_be_removed_never_fails_the_integration(
    tmp_path: Path,
) -> None:
    """Housekeeping must not send a clean integration round the retry ladder -- and
    must not fail silently either: the job's result says what happened."""
    handler = BuildIntegrateHandler(
        integration=InMemoryIntegrationBranch(tmp_path, default=MergeOutcome(ok=True, detail="")),
        gates=ScriptedGateRunner(),
        ledger=LedgerViews.build(InMemoryLedgerRepository(None)),
        jobs=FakeJobRepository(),
        clock=FixedClock(),
        ledger_reader=_EventReader([]),  # type: ignore[arg-type]
        worktrees=_Worktrees(fails=True),
    )

    outcome = await handler.handle(_job())

    assert isinstance(outcome, Success)
    assert outcome.result["worktree_removed"] is False
    assert "worktree is locked" in str(outcome.result["worktree_error"])


# ── a repair that cannot change the failure parks instead of repairing again ─


def _integrate_raised(cycle: int, finding_id: str, text: str, *, at=None):  # type: ignore[no-untyped-def]
    from vibey.domain.engine.models.event_kind import EventKind

    event = _integrate_finding(EventKind.FINDING_RAISED, finding_id, cycle=cycle)
    return replace(
        event, payload={"finding_id": finding_id, "text": text}, produced_at=at or event.produced_at
    )


async def _recorded_failure(tmp_path: Path) -> str:
    """The text this handler records for a failed integration, so the tests need not guess it."""
    ledger = InMemoryLedgerRepository(None)
    await _repairing_handler(tmp_path, merge_ok=False, events=[], ledger=ledger).handle(_job())
    (raised,) = [e for e in ledger.events if e.kind == "FindingRaised"]
    return str(raised.payload["text"])


def _unchanged(job, text: str, count: int = 2):  # type: ignore[no-untyped-def]
    from vibey.domain.engine.models.event_kind import EventKind

    history = []
    for index in range(count):
        finding_id = f"f_integrate_item-1_{index:08d}"
        history.append(_integrate_raised(job.cycle, finding_id, text))
        history.append(_integrate_finding(EventKind.FINDING_RESOLVED, finding_id, cycle=job.cycle))
    return history


async def test_an_integration_two_repairs_left_failing_the_same_way_parks(tmp_path: Path) -> None:
    from vibey.application.engine.models.park import Park

    job = _job()
    text = await _recorded_failure(tmp_path)
    ledger, jobs = InMemoryLedgerRepository(None), FakeJobRepository()
    handler = _repairing_handler(
        tmp_path, merge_ok=False, events=_unchanged(job, text), jobs=jobs, ledger=ledger
    )

    outcome = await handler.handle(job)

    assert isinstance(outcome, Park)
    assert outcome.request.kind == "repair_not_converging"
    assert "failed integration the same way 3 times running" in outcome.request.prompt
    assert "conflict in greet.py" in outcome.request.prompt
    assert not [e for e in ledger.events if e.kind == "FindingRaised"]
    assert jobs._jobs == {}


async def test_an_integration_failing_differently_each_time_is_still_repaired(
    tmp_path: Path,
) -> None:
    from vibey.domain.engine.models.event_kind import EventKind

    job = _job()
    history = [
        _integrate_raised(job.cycle, "f_integrate_item-1_00000000", "conflict in a.py"),
        _integrate_finding(EventKind.FINDING_RESOLVED, "f_integrate_item-1_00000000", cycle=1),
        _integrate_raised(job.cycle, "f_integrate_item-1_00000001", "build failed"),
        _integrate_finding(EventKind.FINDING_RESOLVED, "f_integrate_item-1_00000001", cycle=1),
    ]
    handler = _repairing_handler(tmp_path, merge_ok=False, events=history)

    outcome = await handler.handle(job)

    assert isinstance(outcome, Defer) and "repair enqueued" in outcome.detail


async def test_an_answer_resets_the_integration_count_too(tmp_path: Path) -> None:
    from tests.application.fakes import FakeHumanGateRepository
    from vibey.application.engine.models.park import Park

    job = _job()
    text = await _recorded_failure(tmp_path)
    history = _unchanged(job, text)
    gates = FakeHumanGateRepository()

    def handler():  # type: ignore[no-untyped-def]
        return BuildIntegrateHandler(
            integration=InMemoryIntegrationBranch(
                tmp_path, default=MergeOutcome(ok=False, detail="conflict in greet.py")
            ),
            gates=ScriptedGateRunner(),
            ledger=LedgerViews.build(InMemoryLedgerRepository(None)),
            jobs=FakeJobRepository(),
            clock=FixedClock(),
            ledger_reader=_EventReader(history),  # type: ignore[arg-type]
            human_gates=gates,  # type: ignore[arg-type]
        )

    parked = await handler().handle(job)
    assert isinstance(parked, Park) and parked.request.kind == "repair_not_converging"
    gate = await gates.raise_gate(job.project_id, job.id, parked.request)
    await gates.answer(gate.gate_id, answer={}, answered_by="operator")

    assert isinstance(await handler().handle(job), Defer)


async def test_a_runners_setup_runs_before_the_integration_gate(tmp_path: Path) -> None:
    calls: list[str] = []

    class Setup:
        async def ensure(self, directory: Path, command: str) -> GateResult | None:
            calls.append(command)
            return None

    gates = ScriptedGateRunner()
    handler = BuildIntegrateHandler(
        declared=DeclaredRunner(setup="uv sync"),
        setup=Setup(),
        integration=InMemoryIntegrationBranch(tmp_path, default=MergeOutcome(ok=True, detail="")),
        gates=gates,
        ledger=LedgerViews.build(InMemoryLedgerRepository(None)),
        jobs=FakeJobRepository(),
        clock=FixedClock(),
        ledger_reader=_EventReader([]),  # type: ignore[arg-type]
    )

    assert isinstance(await handler.handle(_job()), Success)
    assert calls == ["uv sync"]
    assert gates.argvs == [("true",)]


async def test_a_failing_setup_fails_the_integration_gate_without_running_it(
    tmp_path: Path,
) -> None:
    gates = ScriptedGateRunner()
    handler = BuildIntegrateHandler(
        declared=DeclaredRunner(setup="uv sync"),
        setup=ScriptedCheckoutSetup(GateResult(2, "", "lockfile out of date")),
        integration=InMemoryIntegrationBranch(tmp_path, default=MergeOutcome(ok=True, detail="")),
        gates=gates,
        ledger=LedgerViews.build(InMemoryLedgerRepository(None)),
        jobs=FakeJobRepository(),
        clock=FixedClock(),
        ledger_reader=_EventReader([]),  # type: ignore[arg-type]
    )

    outcome = await handler.handle(_job())

    assert isinstance(outcome, Defer) and "repair enqueued" in outcome.detail
    assert gates.argvs == []


async def test_services_that_cannot_start_park_integration(tmp_path: Path) -> None:
    gates = ScriptedGateRunner()
    handler = BuildIntegrateHandler(
        services=ScriptedCheckoutServices(GateResult(1, "", "no database")),
        integration=InMemoryIntegrationBranch(tmp_path, default=MergeOutcome(ok=True, detail="")),
        gates=gates,
        ledger=LedgerViews.build(InMemoryLedgerRepository(None)),
        jobs=FakeJobRepository(),
        clock=FixedClock(),
        ledger_reader=_EventReader([]),  # type: ignore[arg-type]
    )

    outcome = await handler.handle(_job())

    assert isinstance(outcome, Park)
    assert gates.argvs == []


@pytest.mark.parametrize("failure", [None, GateResult(1, "", "still in use")])
async def test_an_integrated_items_services_are_removed_with_its_checkout(
    tmp_path: Path, failure: GateResult | None
) -> None:
    class Services(ScriptedCheckoutServices):
        async def ensure(self, directory: Path) -> GateResult | None:
            return None

    services = Services(failure)
    worktrees = InMemoryWorktrees(tmp_path)
    handler = BuildIntegrateHandler(
        services=services,
        worktrees=worktrees,
        integration=InMemoryIntegrationBranch(tmp_path, default=MergeOutcome(ok=True, detail="")),
        gates=ScriptedGateRunner(),
        ledger=LedgerViews.build(InMemoryLedgerRepository(None)),
        jobs=FakeJobRepository(),
        clock=FixedClock(),
        ledger_reader=_EventReader([]),  # type: ignore[arg-type]
    )

    outcome = await handler.handle(_job())

    assert isinstance(outcome, Success)
    assert services.released == [worktrees.path_for("item-1")]
    assert outcome.result["worktree_removed"] is True
    assert ("services_error" in outcome.result) is (failure is not None)


class _FailsOnce:
    """A gate that fails its first run and passes every run after."""

    def __init__(self, first: GateResult) -> None:
        self.runs = 0
        self._first = first

    async def run(self, argv: tuple[str, ...], *, cwd: Path) -> GateResult:
        self.runs += 1
        return self._first if self.runs == 1 else GateResult(0, "1 passed", "")


@pytest.mark.parametrize(("rerun", "code", "runs"), [(True, 1, 2), (False, 1, 1), (True, 124, 1)])
async def test_a_gate_that_fails_once_is_run_again_before_a_repair_is_bought(
    tmp_path: Path, rerun: bool, code: int, runs: int
) -> None:
    """Selah #57: one intermittent test cost four repair rounds. A timeout is not re-run."""
    gates = _FailsOnce(GateResult(code, "FAILED test_simultaneous", ""))
    ledger = InMemoryLedgerRepository(None)
    handler = BuildIntegrateHandler(
        integration=InMemoryIntegrationBranch(tmp_path, default=MergeOutcome(ok=True, detail="")),
        gates=gates,
        ledger=LedgerViews.build(ledger),
        jobs=FakeJobRepository(),
        clock=FixedClock(),
        ledger_reader=_EventReader([]),  # type: ignore[arg-type]
        rerun_failed=rerun,
    )

    outcome = await handler.handle(_job())

    assert gates.runs == runs
    assert isinstance(outcome, Success if runs == 2 else Defer)
    if runs == 2:
        recorded = " ".join(str(event.payload) for event in ledger.events)
        assert "flaky: failed once, passed on a re-run" in recorded
        assert "FAILED test_simultaneous" in recorded


@pytest.mark.parametrize(
    ("kind", "state"),
    [
        ("build.verify", JobState.READY),
        ("build.verify", JobState.AWAITING_HUMAN),
        ("build.implement", JobState.LEASED),
    ],
)
async def test_an_item_still_being_judged_is_not_integrated(
    tmp_path: Path, kind: str, state: JobState
) -> None:
    """Selah #52: a deferred integrate retried while the repair's verify was still queued,
    merged the unverified repair and removed the worktree that verify was to run in."""
    integration = InMemoryIntegrationBranch(tmp_path, default=MergeOutcome(ok=True, detail=""))
    jobs = FakeJobRepository()
    job = _job()
    other = replace(job, id=uuid4(), kind=kind, state=state)
    jobs._jobs[other.id] = other
    handler = BuildIntegrateHandler(
        integration=integration,
        gates=ScriptedGateRunner(),
        ledger=LedgerViews.build(InMemoryLedgerRepository(None)),
        jobs=jobs,
        clock=FixedClock(),
        ledger_reader=_EventReader([]),  # type: ignore[arg-type]
    )

    outcome = await handler.handle(job)

    assert isinstance(outcome, Defer)
    assert outcome.waiting
    assert "item-1" in outcome.detail
    assert integration.merged == []


async def test_a_settled_or_unrelated_job_does_not_hold_integration(tmp_path: Path) -> None:
    integration = InMemoryIntegrationBranch(tmp_path, default=MergeOutcome(ok=True, detail=""))
    jobs = FakeJobRepository()
    job = _job()
    for other in (
        replace(job, id=uuid4(), kind="build.verify", state=JobState.SUCCEEDED),
        replace(job, id=uuid4(), kind="build.implement", state=JobState.FAILED),
        replace(job, id=uuid4(), kind="build.verify", work_item_id="item-2"),
    ):
        jobs._jobs[other.id] = other
    handler = BuildIntegrateHandler(
        integration=integration,
        gates=ScriptedGateRunner(),
        ledger=LedgerViews.build(InMemoryLedgerRepository(None)),
        jobs=jobs,
        clock=FixedClock(),
        ledger_reader=_EventReader([]),  # type: ignore[arg-type]
    )

    assert isinstance(await handler.handle(job), Success)


def _gating(tmp_path: Path, gates: ScriptedGateRunner, *, events=(), jobs=None, **declared):  # type: ignore[no-untyped-def]
    ledger = InMemoryLedgerRepository(None)
    integration = InMemoryIntegrationBranch(tmp_path)
    handler = BuildIntegrateHandler(
        integration=integration,
        gates=gates,
        ledger=LedgerViews.build(ledger),
        jobs=jobs or FakeJobRepository(),
        clock=FixedClock(),
        ledger_reader=_EventReader(list(events)),  # type: ignore[arg-type]
        declared=DeclaredRunner(**declared),
        rerun_failed=False,
    )
    return handler, integration, ledger


def _checking(*, work_item_id: str = "item-1"):  # type: ignore[no-untyped-def]
    return _job(work_item_id=work_item_id, payload={"verification": {"commands": ("pytest",)}})


_RED = GateResult(1, "", "2 heads")


async def test_a_merge_that_fails_its_checks_is_taken_back_off_the_integration_branch(
    tmp_path: Path,
) -> None:
    jobs = FakeJobRepository()
    handler, integration, _ = _gating(tmp_path, ScriptedGateRunner({("pytest",): _RED}), jobs=jobs)

    outcome = await handler.handle(_checking())

    assert isinstance(outcome, Defer)
    assert integration.undone == ["item-1"]
    repair = next(iter(jobs._jobs.values()))
    assert "git merge" in str(repair.payload["repair_detail"])


async def test_reconcile_commands_run_after_the_merge_and_their_changes_are_kept(
    tmp_path: Path,
) -> None:
    gates = ScriptedGateRunner()
    handler, integration, _ = _gating(tmp_path, gates, reconcile=("join heads",))

    assert isinstance(await handler.handle(_checking()), Success)

    assert gates.argvs == [("join", "heads"), ("pytest",)]
    assert integration.absorbed == ["item-1"]


@pytest.mark.parametrize(
    ("result", "outcome_type"),
    [(GateResult(1, "", "no"), Defer), (GateResult(127, "", "missing", False), Park)],
)
async def test_a_reconcile_command_that_fails_stops_the_merge(
    tmp_path: Path, result: GateResult, outcome_type: type
) -> None:
    gates = ScriptedGateRunner({("join",): result})
    handler, integration, _ = _gating(tmp_path, gates, reconcile=("join",))

    assert isinstance(await handler.handle(_checking()), outcome_type)

    assert integration.undone == ["item-1"] and integration.absorbed == []
    assert gates.argvs == [("join",)]


class _RedOnlyOnce(ScriptedGateRunner):
    """Fails after the merge, passes on the base."""

    async def run(self, argv: tuple[str, ...], *, cwd: Path) -> GateResult:
        self.ran.append((argv, cwd))
        return _RED if len(self.ran) == 1 else GateResult(0, "ok", "")


def _event(project_id: UUID, kind: EventKind, payload: dict[str, object], *, job_id: UUID):  # type: ignore[no-untyped-def]
    return LedgerEvent(
        event_id=uuid4(),
        project_id=project_id,
        cycle=1,
        phase=Phase.BUILD,
        seq=1,
        kind=kind,
        job_id=job_id,
        engine_id=None,
        correlation_id=uuid4(),
        causation_id=None,
        provenance=Provenance.AGENT,
        produced_at=FixedClock().now(),
        payload=payload,
        digest=Ledger.digest_event(payload),
    )


def _passed_before(project_id: UUID, work_item_id: str, command: str):  # type: ignore[no-untyped-def]
    evidence = ItemEvidence(work_item_id, (GateRun(command, 0, "ok"),))
    return _event(
        project_id, EventKind.ARTIFACT_PRODUCED, evidence.to_payload(cycle=1), job_id=uuid4()
    )


async def test_a_check_already_failing_without_this_item_is_not_blamed_on_it(
    tmp_path: Path,
) -> None:
    job = _checking()
    jobs = FakeJobRepository()
    gates = ScriptedGateRunner({("pytest",): _RED})
    handler, _, _ = _gating(
        tmp_path, gates, jobs=jobs, events=(_passed_before(job.project_id, "item-0", "pytest"),)
    )

    await handler.handle(job)

    assert gates.argvs == [("pytest",), ("pytest",)]  # after the merge, then on the base
    repair = next(iter(jobs._jobs.values()))
    assert "already fails `pytest` without this item" in str(repair.payload["repair_detail"])
    assert "item-0" in str(repair.payload["repair_detail"])


async def test_a_check_the_item_itself_broke_is_still_its_own(tmp_path: Path) -> None:
    job = _checking()
    jobs = FakeJobRepository()
    gates = _RedOnlyOnce()
    handler, _, _ = _gating(
        tmp_path, gates, jobs=jobs, events=(_passed_before(job.project_id, "item-0", "pytest"),)
    )

    await handler.handle(job)

    assert "already fails" not in str(next(iter(jobs._jobs.values())).payload["repair_detail"])


async def test_a_broken_base_is_repaired_by_one_item_while_the_others_wait(
    tmp_path: Path,
) -> None:
    job = _checking(work_item_id="item-2")
    jobs = FakeJobRepository()
    open_repair = _event(
        job.project_id,
        EventKind.FINDING_RAISED,
        {
            "finding_id": "f_integrate_item-1_aa",
            "text": "the integration branch already fails `pytest` without this item",
        },
        job_id=uuid4(),
    )
    handler, _, _ = _gating(
        tmp_path,
        ScriptedGateRunner({("pytest",): _RED}),
        jobs=jobs,
        events=(_passed_before(job.project_id, "item-0", "pytest"), open_repair),
    )

    outcome = await handler.handle(job)

    assert isinstance(outcome, Defer)
    assert "item-1" in outcome.detail
    assert jobs._jobs == {}


@pytest.mark.parametrize(
    ("scripted", "argvs"),
    [(None, [("join",), ("pytest",)]), (GateResult(1, "", "no deps"), [])],
)
async def test_reconciling_sets_the_checkout_up_first(
    tmp_path: Path, scripted: GateResult | None, argvs: list[tuple[str, ...]]
) -> None:
    gates = ScriptedGateRunner()
    integration = InMemoryIntegrationBranch(tmp_path)
    handler = BuildIntegrateHandler(
        integration=integration,
        gates=gates,
        ledger=LedgerViews.build(InMemoryLedgerRepository(None)),
        jobs=FakeJobRepository(),
        clock=FixedClock(),
        ledger_reader=_EventReader([]),  # type: ignore[arg-type]
        declared=DeclaredRunner(reconcile=("join",), setup="npm ci"),
        setup=ScriptedCheckoutSetup(scripted),
    )

    await handler.handle(_checking())

    assert gates.argvs == argvs
    assert integration.undone == ([] if scripted is None else ["item-1"])


async def test_only_another_items_open_repair_of_the_base_is_waited_for(tmp_path: Path) -> None:
    job = _checking(work_item_id="item-2")
    marker = "already fails `pytest` without this item"

    def finding(kind: EventKind, finding_id: str):  # type: ignore[no-untyped-def]
        payload: dict[str, object] = {"finding_id": finding_id, "text": marker}
        return _event(job.project_id, kind, payload, job_id=uuid4())

    unreadable = _event(job.project_id, EventKind.ARTIFACT_PRODUCED, {}, job_id=uuid4())
    events = (
        unreadable,
        _passed_before(job.project_id, "item-2", "pytest"),  # its own run says nothing
        _passed_before(job.project_id, "item-0", "pytest"),
        finding(EventKind.FINDING_RAISED, "f_review_x"),
        finding(EventKind.FINDING_RAISED, "f_integrate_item-1_aa"),
        finding(EventKind.FINDING_RESOLVED, "f_integrate_item-1_aa"),
        finding(EventKind.FINDING_RAISED, "f_integrate_item-2_bb"),  # its own
        _passed_before(job.project_id, "item-3", "ruff"),
        _event(
            job.project_id,
            EventKind.FINDING_RAISED,
            {"finding_id": "f_integrate_item-4_cc", "text": "another failure"},
            job_id=uuid4(),
        ),
        replace(finding(EventKind.FINDING_RAISED, "f_integrate_item-5_dd"), cycle=2),
    )
    jobs = FakeJobRepository()
    handler, _, _ = _gating(
        tmp_path, ScriptedGateRunner({("pytest",): _RED}), jobs=jobs, events=events
    )

    outcome = await handler.handle(job)

    # No other item's repair is open, so this goes on to its own repair, already in flight.
    assert isinstance(outcome, Defer)
    assert outcome.detail == "integration of 'item-2' failing; repair in flight"
