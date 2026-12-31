# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
import dataclasses
from collections.abc import Sequence
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

import pytest

from tests.application.fakes import FakeJobRepository, handle_leased, make_job
from tests.fakes.build import (
    InMemoryWorktrees,
    ScriptedCheckoutServices,
    ScriptedCheckoutSetup,
    ScriptedGateRunner,
)
from tests.fakes.ledger import LedgerViews
from tests.fakes.ledger_repository import InMemoryLedgerRepository
from tests.fakes.measurement import InMemoryMeasurements
from vibey.application.engine.contracts.run_spec import RunSpec
from vibey.application.engine.models.defer import Defer
from vibey.application.engine.models.failure import Failure
from vibey.application.engine.models.gate_result import GateResult
from vibey.application.engine.models.success import Success
from vibey.application.engine.models.verify_independence_policy import VerifyIndependencePolicy
from vibey.application.engine.services.build_verify_handler import BuildVerifyHandler
from vibey.domain.engine.models.declared_runner import DeclaredRunner
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.failure_class import FailureClass
from vibey.domain.engine.models.job_state import JobState
from vibey.domain.engine.models.measured_outcome import MeasuredOutcome
from vibey.domain.engine.models.subject_kind import SubjectKind
from vibey.infrastructure.engine.services.claudeloop_local_descriptors import (
    ClaudeloopLocalDescriptors,
)
from vibey.infrastructure.engine.services.scripted_engine import ScriptedEngine


class FixedClock:
    def now(self) -> datetime:
        return datetime(2026, 8, 19, tzinfo=UTC)


def _job(**overrides: object):  # type: ignore[no-untyped-def]
    job = replace(
        make_job(uuid4()),
        kind="build.verify",
        work_item_id="item-1",
        payload={"verification": {"commands": ("pytest",), "criteria_checked": ("AC-1",)}},
        requirement={"implementer_engine_id": "codexloop"},
    )
    return replace(job, **overrides) if overrides else job


async def test_successful_verify_runs_gates_reviews_the_diff_and_enqueues_integrate(
    tmp_path: Path,
) -> None:
    reviewer = ScriptedEngine(
        descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP, base_dir=tmp_path / "engine"
    )
    gates = ScriptedGateRunner()
    ledger = InMemoryLedgerRepository(None)
    jobs = FakeJobRepository()
    handler = BuildVerifyHandler(
        worktrees=InMemoryWorktrees(tmp_path),
        gates=gates,
        reviewer=reviewer,
        ledger=LedgerViews.build(ledger),
        jobs=jobs,
        clock=FixedClock(),
    )

    job = _job()
    jobs.seed_leased(job)  # the leased parent the follow-up depends on
    outcome = await handle_leased(handler, job)

    assert isinstance(outcome, Success)
    assert outcome.result == {
        "work_item_id": "item-1",
        "gates_run": 1,
        "independent_review": True,
    }
    assert gates.argvs[0] == ("pytest",)
    assert gates.argvs[-1] == ("git", "diff", "HEAD")
    assert any(event.kind == "VerdictRendered" for event in ledger.events)

    # The follow-up depends on this job, which is still leased, so it is not claimable
    # yet (as in Postgres); read it back by its kind.
    (enqueued,) = await jobs.list_for_cycle(job.project_id, cycle=job.cycle, kind="build.integrate")
    assert enqueued.kind == "build.integrate"
    assert jobs.dependencies[enqueued.id] == (job.id,)
    assert enqueued.work_item_id == "item-1"


async def test_rejects_wrong_kind_and_missing_work_item_id(tmp_path: Path) -> None:
    reviewer = ScriptedEngine(
        descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP, base_dir=tmp_path / "engine"
    )
    handler = BuildVerifyHandler(
        worktrees=InMemoryWorktrees(tmp_path),
        gates=ScriptedGateRunner(),
        reviewer=reviewer,
        ledger=LedgerViews.build(InMemoryLedgerRepository(None)),
        jobs=FakeJobRepository(),
        clock=FixedClock(),
    )

    wrong_kind = replace(make_job(uuid4()), kind="build.implement")
    assert await handle_leased(handler, wrong_kind) == Failure(
        FailureClass.VIBEY, "expected build.verify job"
    )
    missing_item = replace(make_job(uuid4()), kind="build.verify", work_item_id=None)
    assert await handle_leased(handler, missing_item) == Failure(
        FailureClass.VIBEY, "build.verify job is missing work_item_id"
    )


async def test_rejects_a_reviewer_that_matches_the_implementer(tmp_path: Path) -> None:
    reviewer = ScriptedEngine(
        descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP, base_dir=tmp_path / "engine"
    )
    handler = BuildVerifyHandler(
        worktrees=InMemoryWorktrees(tmp_path),
        gates=ScriptedGateRunner(),
        reviewer=reviewer,
        ledger=LedgerViews.build(InMemoryLedgerRepository(None)),
        jobs=FakeJobRepository(),
        clock=FixedClock(),
    )

    job = _job(requirement={"implementer_engine_id": "claudeloop"})
    outcome = await handle_leased(handler, job)

    assert outcome == Failure(FailureClass.VIBEY, "verifier must differ from the implementer")


async def test_a_one_engine_pool_verifies_its_own_work_and_says_so(tmp_path: Path) -> None:
    """The wave-0 blocker: with only one engine configured there is nobody
    else to review, and refusing meant BUILD never finished. The review is
    allowed -- and the weakened independence goes into the ledger as a
    decision and into the job result, so nobody has to guess."""
    ledger = InMemoryLedgerRepository(None)
    jobs = FakeJobRepository()
    handler = BuildVerifyHandler(
        worktrees=InMemoryWorktrees(tmp_path),
        gates=ScriptedGateRunner(),
        reviewer=ScriptedEngine(
            descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP, base_dir=tmp_path / "engine"
        ),
        ledger=LedgerViews.build(ledger),
        jobs=jobs,
        clock=FixedClock(),
        independence=VerifyIndependencePolicy(
            pool=frozenset({EngineId.CLAUDELOOP}), clock=FixedClock()
        ),
    )

    job = _job(requirement={"implementer_engine_id": "claudeloop"})
    jobs.seed_leased(job)  # the leased parent the follow-up depends on
    outcome = await handle_leased(handler, job)

    assert isinstance(outcome, Success)
    assert outcome.result == {
        "work_item_id": "item-1",
        "gates_run": 1,
        "independent_review": False,
    }
    (decision,) = [e for e in ledger.events if e.kind == "DecisionRecorded"]
    # Derived from the work item, not minted: a replayed verify job
    # restates this decision instead of growing a new one per attempt.
    assert decision.payload["decision_id"] == "d_verify_independence_item-1"
    assert decision.payload["independent_review"] is False
    assert decision.payload["pool"] == ["claudeloop"]
    assert "claudeloop" in str(decision.payload["title"])
    assert decision.produced_at == datetime(2026, 8, 19, tzinfo=UTC)
    # The work still went all the way through.
    # The follow-up depends on this job, which is still leased, so it is not claimable
    # yet (as in Postgres); read it back by its kind.
    (enqueued,) = await jobs.list_for_cycle(job.project_id, cycle=job.cycle, kind="build.integrate")
    assert enqueued.kind == "build.integrate"
    assert jobs.dependencies[enqueued.id] == (job.id,)


async def test_a_pool_with_a_second_engine_still_rejects_a_self_review(tmp_path: Path) -> None:
    """The independence rule is untouched wherever it can be honored."""
    ledger = InMemoryLedgerRepository(None)
    handler = BuildVerifyHandler(
        worktrees=InMemoryWorktrees(tmp_path),
        gates=ScriptedGateRunner(),
        reviewer=ScriptedEngine(
            descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP, base_dir=tmp_path / "engine"
        ),
        ledger=LedgerViews.build(ledger),
        jobs=FakeJobRepository(),
        clock=FixedClock(),
        independence=VerifyIndependencePolicy(
            pool=frozenset({EngineId.CLAUDELOOP, EngineId.CODEXLOOP}), clock=FixedClock()
        ),
    )

    outcome = await handle_leased(
        handler, _job(requirement={"implementer_engine_id": "claudeloop"})
    )

    assert outcome == Failure(FailureClass.VIBEY, "verifier must differ from the implementer")
    assert not ledger.events


async def test_a_rotated_reviewer_records_no_waiver(tmp_path: Path) -> None:
    """A solo-pool policy must not make every verify look non-independent:
    the waiver only ever fires when the reviewer *is* the implementer."""
    ledger = InMemoryLedgerRepository(None)
    handler = BuildVerifyHandler(
        worktrees=InMemoryWorktrees(tmp_path),
        gates=ScriptedGateRunner(),
        reviewer=ScriptedEngine(
            descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP, base_dir=tmp_path / "engine"
        ),
        ledger=LedgerViews.build(ledger),
        jobs=FakeJobRepository(),
        clock=FixedClock(),
        independence=VerifyIndependencePolicy(
            pool=frozenset({EngineId.CLAUDELOOP}), clock=FixedClock()
        ),
    )

    outcome = await handle_leased(handler, _job())

    assert isinstance(outcome, Success)
    assert outcome.result["independent_review"] is True
    assert [e for e in ledger.events if e.kind == "DecisionRecorded"] == []


async def test_a_failing_gate_command_fails_as_work(tmp_path: Path) -> None:
    reviewer = ScriptedEngine(
        descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP, base_dir=tmp_path / "engine"
    )
    gates = ScriptedGateRunner(default=GateResult(1, "", "assertion failed"))
    handler = BuildVerifyHandler(
        worktrees=InMemoryWorktrees(tmp_path),
        gates=gates,
        reviewer=reviewer,
        ledger=LedgerViews.build(InMemoryLedgerRepository(None)),
        jobs=FakeJobRepository(),
        clock=FixedClock(),
    )

    outcome = await handle_leased(handler, _job())

    assert isinstance(outcome, Failure)
    assert outcome.failure_class is FailureClass.WORK
    assert "pytest" in outcome.detail
    assert "assertion failed" in outcome.detail
    assert gates.argvs == [("pytest",)]  # git diff never runs after a gate failure


async def test_no_criteria_checked_fails_as_work(tmp_path: Path) -> None:
    reviewer = ScriptedEngine(
        descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP, base_dir=tmp_path / "engine"
    )
    handler = BuildVerifyHandler(
        worktrees=InMemoryWorktrees(tmp_path),
        gates=ScriptedGateRunner(),
        reviewer=reviewer,
        ledger=LedgerViews.build(InMemoryLedgerRepository(None)),
        jobs=FakeJobRepository(),
        clock=FixedClock(),
    )

    job = _job(payload={"verification": {"commands": (), "criteria_checked": ()}})
    outcome = await handle_leased(handler, job)

    assert isinstance(outcome, Failure)
    assert outcome.failure_class is FailureClass.WORK
    assert "no acceptance criteria" in outcome.detail


async def test_reviewer_rejection_fails_as_work(tmp_path: Path) -> None:
    now = datetime(2026, 1, 1, tzinfo=UTC).isoformat()
    reviewer = ScriptedEngine(
        descriptor=ClaudeloopLocalDescriptors.CODEXLOOP,
        base_dir=tmp_path / "engine",
        script=[{"kind": "SessionSeeded", "at": now, "payload": {"seed_digest": "d1"}}],
    )
    handler = BuildVerifyHandler(
        worktrees=InMemoryWorktrees(tmp_path),
        gates=ScriptedGateRunner(),
        reviewer=reviewer,
        ledger=LedgerViews.build(InMemoryLedgerRepository(None)),
        jobs=FakeJobRepository(),
        clock=FixedClock(),
    )

    job = _job(requirement={"implementer_engine_id": "claudeloop"})
    outcome = await handle_leased(handler, job)

    assert outcome == Failure(FailureClass.WORK, "diff review did not approve this work item")


async def test_reviewer_rejection_with_exit_code_uses_engine_attribution(tmp_path: Path) -> None:
    now = datetime(2026, 1, 1, tzinfo=UTC).isoformat()
    reviewer = ScriptedEngine(
        descriptor=ClaudeloopLocalDescriptors.CODEXLOOP,
        base_dir=tmp_path / "engine",
        script=[{"kind": "SessionSeeded", "at": now, "payload": {"seed_digest": "d1"}}],
        exit_code_script=[137],
    )
    handler = BuildVerifyHandler(
        worktrees=InMemoryWorktrees(tmp_path),
        gates=ScriptedGateRunner(),
        reviewer=reviewer,
        ledger=LedgerViews.build(InMemoryLedgerRepository(None)),
        jobs=FakeJobRepository(),
        clock=FixedClock(),
    )

    outcome = await handle_leased(
        handler, _job(requirement={"implementer_engine_id": "claudeloop"})
    )

    assert outcome == Failure(
        FailureClass.ENGINE,
        "diff review did not approve this work item (exit code 137)",
    )


async def test_a_reviewer_whose_backend_is_misconfigured_parks_rather_than_rejects(
    tmp_path: Path,
) -> None:
    """Exit 78: the reviewer never judged the diff, so recording a rejection would be
    false and retrying would repeat the same fault. The job parks for the fix."""
    from vibey.application.engine.models.park import Park
    from vibey.infrastructure.engine.services.claudeloop_local_descriptors import (
        ClaudeloopLocalDescriptors,
    )

    now = datetime(2026, 1, 1, tzinfo=UTC).isoformat()
    reviewer = ScriptedEngine(
        descriptor=ClaudeloopLocalDescriptors.claudeloop_local(),
        base_dir=tmp_path / "engine",
        script=[{"kind": "SessionSeeded", "at": now, "payload": {"seed_digest": "d1"}}],
        exit_code_script=[78],
    )
    handler = BuildVerifyHandler(
        worktrees=InMemoryWorktrees(tmp_path),
        gates=ScriptedGateRunner(),
        reviewer=reviewer,
        ledger=LedgerViews.build(InMemoryLedgerRepository(None)),
        jobs=FakeJobRepository(),
        clock=FixedClock(),
    )

    outcome = await handle_leased(handler, _job(requirement={"implementer_engine_id": "qwenloop"}))

    assert isinstance(outcome, Park)
    assert outcome.request.kind == "engine_misconfigured"
    assert "`claudeloop doctor --profile local`" in outcome.request.prompt


def test_gate_output_tail_prefers_both_streams_and_labels_stdout() -> None:
    """pytest prints the actual failure to stdout; stderr often carries
    only warnings. Both must appear (tail-capped), or the operator sees a
    deprecation warning and no failure -- caught live."""
    from vibey.application.engine.services.build_verify_handler import BuildVerifyHandler

    both = BuildVerifyHandler.gate_output_tail(
        GateResult(1, "FAILED test_x - assert 1 == 0", "some warning")
    )
    assert "some warning" in both
    assert "[stdout] FAILED test_x" in both

    stdout_only = BuildVerifyHandler.gate_output_tail(GateResult(1, "FAILED test_y", ""))
    assert stdout_only == "[stdout] FAILED test_y"

    stderr_only = BuildVerifyHandler.gate_output_tail(GateResult(1, "", "boom"))
    assert stderr_only == "boom"

    silent = BuildVerifyHandler.gate_output_tail(GateResult(1, "", ""))
    assert silent == "(no output)"

    capped = BuildVerifyHandler.gate_output_tail(GateResult(1, "x" * 5000, ""), limit=100)
    assert len(capped) <= 120


# ── the verify repair loop ───────────────────────────────────────────────────


def _repair_policy(events: list) -> "VerifyRepairPolicy":  # type: ignore[no-untyped-def]  # noqa: F821
    from datetime import UTC, datetime, timedelta

    from vibey.application.engine.models.verify_repair_policy import VerifyRepairPolicy

    class _Reader:
        async def all_for_project(self, project_id):  # type: ignore[no-untyped-def]
            return tuple(events)

    class _Clock:
        def now(self):  # type: ignore[no-untyped-def]
            return datetime(2026, 8, 19, tzinfo=UTC)

    return VerifyRepairPolicy(
        ledger_reader=_Reader(), clock=_Clock(), backoff=timedelta(minutes=10)
    )


def _finding_event(cycle: int, kind: "EventKind", finding_id: str):  # type: ignore[no-untyped-def]  # noqa: F821
    from uuid import uuid4 as _uuid4

    from vibey.domain.engine.models.ledger_event import LedgerEvent
    from vibey.domain.engine.models.phase import Phase as _Phase
    from vibey.domain.engine.models.provenance import Provenance
    from vibey.domain.engine.services.ledger import Ledger

    payload = {"finding_id": finding_id}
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


async def test_first_gate_failure_raises_a_finding_and_enqueues_a_repair(tmp_path: Path) -> None:
    from datetime import UTC as _UTC
    from datetime import datetime as _dt
    from datetime import timedelta as _td

    ledger = InMemoryLedgerRepository(None)
    jobs = FakeJobRepository()
    handler = BuildVerifyHandler(
        worktrees=InMemoryWorktrees(tmp_path),
        gates=ScriptedGateRunner(default=GateResult(1, "", "warning only")),
        reviewer=ScriptedEngine(
            descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP, base_dir=tmp_path / "r"
        ),
        ledger=LedgerViews.build(ledger),
        jobs=jobs,
        clock=FixedClock(),
        repair=_repair_policy([]),
    )

    outcome = await handle_leased(handler, _job())

    from vibey.application.engine.models.defer import Defer

    assert isinstance(outcome, Defer)
    assert outcome.retry_at == _dt(2026, 8, 19, tzinfo=_UTC) + _td(minutes=10)
    assert "repair" in outcome.detail

    (raised,) = [e for e in ledger.events if e.kind == "FindingRaised"]
    finding_id = str(raised.payload["finding_id"])
    assert finding_id.startswith("f_verify_item-1_")

    repair = next(iter(jobs._jobs.values()))
    assert repair.kind == "build.implement"
    assert repair.work_item_id == "item-1"
    assert repair.payload["repair_finding_id"] == finding_id
    assert "warning only" in str(repair.payload["repair_detail"])


async def test_gate_failure_with_a_repair_in_flight_only_defers(tmp_path: Path) -> None:
    from vibey.application.engine.models.defer import Defer
    from vibey.domain.engine.models.event_kind import EventKind

    job = _job()
    open_finding = _finding_event(job.cycle, EventKind.FINDING_RAISED, "f_verify_item-1_aaaa1111")
    ledger = InMemoryLedgerRepository(None)
    jobs = FakeJobRepository()
    handler = BuildVerifyHandler(
        worktrees=InMemoryWorktrees(tmp_path),
        gates=ScriptedGateRunner(default=GateResult(1, "", "")),
        reviewer=ScriptedEngine(
            descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP, base_dir=tmp_path / "r"
        ),
        ledger=LedgerViews.build(ledger),
        jobs=jobs,
        clock=FixedClock(),
        repair=_repair_policy([open_finding]),
    )

    outcome = await handle_leased(handler, job)

    assert isinstance(outcome, Defer)
    assert "in flight" in outcome.detail
    # Only the iteration's trajectory is recorded: no second finding, nothing else.
    assert [event.kind for event in ledger.events] == ["TrajectoryRecorded"]
    assert jobs._jobs == {}


async def test_a_repair_lost_to_a_dead_worker_is_enqueued_by_the_redelivery(
    tmp_path: Path,
) -> None:
    """The finding was recorded and the worker died before the repair was enqueued (#1890):
    deferring on "repair in flight" would then wait for a repair that does not exist."""
    from vibey.application.engine.models.defer import Defer
    from vibey.domain.engine.models.event_kind import EventKind

    job = _job()
    finding = dataclasses.replace(
        _finding_event(job.cycle, EventKind.FINDING_RAISED, "f_verify_item-1_aaaa1111"),
        job_id=job.id,
    )
    jobs = FakeJobRepository()
    handler = BuildVerifyHandler(
        worktrees=InMemoryWorktrees(tmp_path),
        gates=ScriptedGateRunner(default=GateResult(1, "", "assert 1 == 2")),
        reviewer=ScriptedEngine(
            descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP, base_dir=tmp_path / "r"
        ),
        ledger=LedgerViews.build(InMemoryLedgerRepository(None)),
        jobs=jobs,
        clock=FixedClock(),
        repair=_repair_policy([finding]),
    )

    for _ in range(2):
        assert isinstance(await handle_leased(handler, job), Defer)

    (repair,) = jobs._jobs.values()
    assert repair.kind == "build.implement"
    assert repair.payload["repair_finding_id"] == "f_verify_item-1_aaaa1111"
    assert "assert 1 == 2" in str(repair.payload["repair_detail"])


async def test_exhausted_repair_rounds_park_for_a_human(tmp_path: Path) -> None:
    from vibey.application.engine.models.park import Park
    from vibey.domain.engine.models.event_kind import EventKind

    job = _job()
    history = []
    for index in range(3):
        fid = f"f_verify_item-1_{index:08d}"
        history.append(_finding_event(job.cycle, EventKind.FINDING_RAISED, fid))
        history.append(_finding_event(job.cycle, EventKind.FINDING_RESOLVED, fid))
    handler = BuildVerifyHandler(
        worktrees=InMemoryWorktrees(tmp_path),
        gates=ScriptedGateRunner(default=GateResult(1, "", "")),
        reviewer=ScriptedEngine(
            descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP, base_dir=tmp_path / "r"
        ),
        ledger=LedgerViews.build(InMemoryLedgerRepository(None)),
        jobs=FakeJobRepository(),
        clock=FixedClock(),
        repair=_repair_policy(history),
    )

    outcome = await handle_leased(handler, job)

    assert isinstance(outcome, Park)
    assert outcome.request.kind == "verify_repair_exhausted"


async def test_success_resolves_this_items_open_findings(tmp_path: Path) -> None:
    from vibey.domain.engine.models.event_kind import EventKind

    job = _job()
    events = [
        _finding_event(job.cycle, EventKind.FINDING_RAISED, "f_verify_item-1_11111111"),
        _finding_event(job.cycle, EventKind.FINDING_RAISED, "f_verify_item-1_22222222"),
        _finding_event(job.cycle, EventKind.FINDING_RESOLVED, "f_verify_item-1_11111111"),
        # A different item's and a different cycle's findings stay alone.
        _finding_event(job.cycle, EventKind.FINDING_RAISED, "f_verify_other_33333333"),
        _finding_event(job.cycle + 1, EventKind.FINDING_RAISED, "f_verify_item-1_44444444"),
        # A non-finding event that happens to carry a matching id is noise.
        _finding_event(job.cycle, EventKind.DECISION_RECORDED, "f_verify_item-1_55555555"),
    ]
    ledger = InMemoryLedgerRepository(None)
    handler = BuildVerifyHandler(
        worktrees=InMemoryWorktrees(tmp_path),
        gates=ScriptedGateRunner(),
        reviewer=ScriptedEngine(
            descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP, base_dir=tmp_path / "r"
        ),
        ledger=LedgerViews.build(ledger),
        jobs=FakeJobRepository(),
        clock=FixedClock(),
        repair=_repair_policy(events),
    )

    outcome = await handle_leased(handler, job)

    assert isinstance(outcome, Success)
    resolutions = [e for e in ledger.events if e.kind == "FindingResolved"]
    assert [e.payload["finding_id"] for e in resolutions] == ["f_verify_item-1_22222222"]


async def test_without_a_repair_policy_gate_failure_stays_a_plain_failure(
    tmp_path: Path,
) -> None:
    handler = BuildVerifyHandler(
        worktrees=InMemoryWorktrees(tmp_path),
        gates=ScriptedGateRunner(default=GateResult(1, "", "boom")),
        reviewer=ScriptedEngine(
            descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP, base_dir=tmp_path / "r"
        ),
        ledger=LedgerViews.build(InMemoryLedgerRepository(None)),
        jobs=FakeJobRepository(),
        clock=FixedClock(),
    )

    outcome = await handle_leased(handler, _job())

    assert isinstance(outcome, Failure)
    assert outcome.failure_class is FailureClass.WORK


async def test_an_answered_gate_can_grant_more_repair_rounds(tmp_path: Path) -> None:
    """The exhausted park was a dead end: answering un-parked the job,
    the bound re-tripped, and it parked again forever. A max_rounds grant
    in the answer raises the bound."""
    from datetime import UTC as _UTC
    from datetime import datetime as _dt
    from datetime import timedelta as _td

    from tests.application.fakes import FakeHumanGateRepository
    from vibey.application.engine.models.defer import Defer
    from vibey.application.engine.models.park import Park
    from vibey.application.engine.models.verify_repair_policy import VerifyRepairPolicy
    from vibey.domain.engine.models.event_kind import EventKind

    job = _job()
    history = []
    for index in range(3):
        fid = f"f_verify_item-1_{index:08d}"
        history.append(_finding_event(job.cycle, EventKind.FINDING_RAISED, fid))
        history.append(_finding_event(job.cycle, EventKind.FINDING_RESOLVED, fid))

    class _Reader:
        async def all_for_project(self, project_id):  # type: ignore[no-untyped-def]
            return tuple(history)

    class _Clock:
        def now(self):  # type: ignore[no-untyped-def]
            return _dt(2026, 8, 19, tzinfo=_UTC)

    gates = FakeHumanGateRepository()
    policy = VerifyRepairPolicy(
        ledger_reader=_Reader(), clock=_Clock(), backoff=_td(minutes=10), gates=gates
    )

    def _handler_with(policy):  # type: ignore[no-untyped-def]
        return BuildVerifyHandler(
            worktrees=InMemoryWorktrees(tmp_path),
            gates=ScriptedGateRunner(default=GateResult(1, "", "")),
            reviewer=ScriptedEngine(
                descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP, base_dir=tmp_path / "r"
            ),
            ledger=LedgerViews.build(InMemoryLedgerRepository(None)),
            jobs=FakeJobRepository(),
            clock=FixedClock(),
            repair=policy,
        )

    # Without a grant: parks, and the prompt advertises the contract.
    parked = await handle_leased(_handler_with(policy), job)
    assert isinstance(parked, Park)
    assert '"max_rounds"' in parked.request.prompt

    # The human answers the raised gate with a grant; the retry proceeds.
    gate = await gates.raise_gate(job.project_id, job.id, parked.request)
    await gates.answer(gate.gate_id, answer={"max_rounds": 6}, answered_by="operator")
    retried = await handle_leased(_handler_with(policy), job)
    assert isinstance(retried, Defer)
    assert "repair" in retried.detail

    # A grant at or below the burned rounds still parks (pairs form too).
    regate = await gates.raise_gate(job.project_id, job.id, parked.request)
    await gates.answer(regate.gate_id, answer={"answers": {"max_rounds": "2"}}, answered_by="op")
    still_parked = await handle_leased(_handler_with(policy), job)
    assert isinstance(still_parked, Park)


async def test_a_failing_gate_on_a_solo_pool_records_no_waiver(tmp_path: Path) -> None:
    """The ledger is append-only, so the waiver decision may only be written
    once the item really was verified. A solo-pool verify whose gate fails is
    not a verification; if the decision were written before the gates ran it
    would say `item-1` "was verified by its own implementer" forever, with no
    way to take it back."""
    ledger = InMemoryLedgerRepository(None)
    handler = BuildVerifyHandler(
        worktrees=InMemoryWorktrees(tmp_path),
        gates=ScriptedGateRunner(default=GateResult(1, "", "assertion failed")),
        reviewer=ScriptedEngine(
            descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP, base_dir=tmp_path / "engine"
        ),
        ledger=LedgerViews.build(ledger),
        jobs=FakeJobRepository(),
        clock=FixedClock(),
        independence=VerifyIndependencePolicy(
            pool=frozenset({EngineId.CLAUDELOOP}), clock=FixedClock()
        ),
    )

    outcome = await handle_leased(
        handler, _job(requirement={"implementer_engine_id": "claudeloop"})
    )

    assert isinstance(outcome, Failure)
    assert outcome.failure_class is FailureClass.WORK
    assert [e for e in ledger.events if e.kind == "DecisionRecorded"] == []


async def test_a_rejected_self_review_on_a_solo_pool_records_no_waiver(tmp_path: Path) -> None:
    """The other way a solo-pool verify can fail: the gates all pass, and the
    diff review itself says no. The waiver claims the item "was verified by its
    own implementer"; a rejected review verified nothing, so the append-only
    ledger must stay empty here too. This is the path the failing-gate test
    cannot reach -- it returns before the review ever runs."""
    now = datetime(2026, 1, 1, tzinfo=UTC).isoformat()
    ledger = InMemoryLedgerRepository(None)
    handler = BuildVerifyHandler(
        worktrees=InMemoryWorktrees(tmp_path),
        gates=ScriptedGateRunner(),
        reviewer=ScriptedEngine(
            descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP,
            base_dir=tmp_path / "engine",
            script=[{"kind": "SessionSeeded", "at": now, "payload": {"seed_digest": "d1"}}],
        ),
        ledger=LedgerViews.build(ledger),
        jobs=FakeJobRepository(),
        clock=FixedClock(),
        independence=VerifyIndependencePolicy(
            pool=frozenset({EngineId.CLAUDELOOP}), clock=FixedClock()
        ),
    )

    outcome = await handle_leased(
        handler, _job(requirement={"implementer_engine_id": "claudeloop"})
    )

    assert outcome == Failure(FailureClass.WORK, "diff review did not approve this work item")
    assert [e for e in ledger.events if e.kind == "DecisionRecorded"] == []


def test_granted_max_rounds_parses_both_forms_and_rejects_junk() -> None:
    from vibey.application.engine.services.build_verify_handler import BuildVerifyHandler

    assert BuildVerifyHandler.granted_max_rounds({"max_rounds": 6}) == 6
    assert BuildVerifyHandler.granted_max_rounds({"answers": {"max_rounds": "7"}}) == 7
    assert BuildVerifyHandler.granted_max_rounds({"max_rounds": True}) is None
    assert BuildVerifyHandler.granted_max_rounds({"max_rounds": "lots"}) is None
    assert BuildVerifyHandler.granted_max_rounds({"resolution": "fixed by hand"}) is None


def test_granted_amount_parses_floats_and_rejects_junk() -> None:
    from vibey.application.engine.services.build_verify_handler import BuildVerifyHandler

    assert BuildVerifyHandler.granted_amount({"max_dollars": 12.5}, "max_dollars") == 12.5
    assert (
        BuildVerifyHandler.granted_amount({"answers": {"max_dollars": "7.25"}}, "max_dollars")
        == 7.25
    )
    assert BuildVerifyHandler.granted_amount({"max_dollars": True}, "max_dollars") is None
    assert BuildVerifyHandler.granted_amount({"max_dollars": "plenty"}, "max_dollars") is None
    assert BuildVerifyHandler.granted_amount({"unrelated": 1}, "max_dollars") is None


# ── a capacity rejection outranks the diff review's verdict (#215) ───────────


def _capacity_rejected_review() -> list[dict[str, object]]:
    """A reviewer run that hits capacity AND claims completion in the same
    run -- the exact shape the non-negotiable is about: whatever the verdict
    says, the capacity rejection wins."""
    now = datetime(2026, 1, 1, tzinfo=UTC).isoformat()
    return [
        {"kind": "SessionSeeded", "at": now, "payload": {"seed_digest": "d1"}},
        {
            "kind": "CapacityRejected",
            "at": now,
            "payload": {"capacity_state": "CreditsExhausted", "can_purchase": True},
        },
        {
            "kind": "VerdictRendered",
            "at": now,
            "payload": {"complete": True, "remaining_work": [], "summary": "looks fine"},
        },
    ]


async def test_a_capacity_rejected_review_defers_as_capacity_not_a_work_failure(
    tmp_path: Path,
) -> None:
    """#215: verify discarded `capacity_rejected` and went straight to the
    verdict, so a reviewer out of credits either burned an attempt as a WORK
    failure or -- with a completing verdict beside it -- passed the item. It
    must be a capacity Defer (refunded attempt, circuit opened) and nothing
    downstream of an approval may happen."""
    ledger = InMemoryLedgerRepository(None)
    jobs = FakeJobRepository()
    handler = BuildVerifyHandler(
        worktrees=InMemoryWorktrees(tmp_path),
        gates=ScriptedGateRunner(),
        reviewer=ScriptedEngine(
            descriptor=ClaudeloopLocalDescriptors.CODEXLOOP,
            base_dir=tmp_path / "engine",
            script=_capacity_rejected_review(),
        ),
        ledger=LedgerViews.build(ledger),
        jobs=jobs,
        clock=FixedClock(),
    )

    outcome = await handle_leased(
        handler, _job(requirement={"implementer_engine_id": "claudeloop"})
    )

    assert outcome == Defer(
        retry_at=FixedClock().now() + timedelta(minutes=5),
        detail="engine codexloop reported capacity rejection during the diff review",
        capacity=True,
        capacity_state="CreditsExhausted",
    )
    # The rejection itself is still on the record; only the approval is not.
    assert any(event.kind == "CapacityRejected" for event in ledger.events)
    # No build.integrate: the item was never approved.
    assert jobs._jobs == {}


async def test_a_capacity_rejected_self_review_writes_no_waiver_and_resolves_nothing(
    tmp_path: Path,
) -> None:
    """The success path writes to an append-only ledger: it resolves this
    item's open repair findings and, on a solo pool, records that the item
    "was verified by its own implementer". A reviewer that ran out of
    capacity verified nothing, so neither entry may be written."""
    from vibey.domain.engine.models.event_kind import EventKind

    job = _job(requirement={"implementer_engine_id": "claudeloop"})
    open_finding = _finding_event(job.cycle, EventKind.FINDING_RAISED, "f_verify_item-1_aaaa1111")
    ledger = InMemoryLedgerRepository(None)
    jobs = FakeJobRepository()
    handler = BuildVerifyHandler(
        worktrees=InMemoryWorktrees(tmp_path),
        gates=ScriptedGateRunner(),
        reviewer=ScriptedEngine(
            descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP,
            base_dir=tmp_path / "engine",
            script=_capacity_rejected_review(),
        ),
        ledger=LedgerViews.build(ledger),
        jobs=jobs,
        clock=FixedClock(),
        repair=_repair_policy([open_finding]),
        independence=VerifyIndependencePolicy(
            pool=frozenset({EngineId.CLAUDELOOP}), clock=FixedClock()
        ),
    )

    outcome = await handle_leased(handler, job)

    assert isinstance(outcome, Defer)
    assert outcome.capacity is True
    assert "claudeloop" in outcome.detail
    kinds = [event.kind for event in ledger.events]
    assert "DecisionRecorded" not in kinds
    assert "FindingResolved" not in kinds
    assert jobs._jobs == {}


async def test_the_capacity_backoff_is_configurable(tmp_path: Path) -> None:
    handler = BuildVerifyHandler(
        worktrees=InMemoryWorktrees(tmp_path),
        gates=ScriptedGateRunner(),
        reviewer=ScriptedEngine(
            descriptor=ClaudeloopLocalDescriptors.CODEXLOOP,
            base_dir=tmp_path / "engine",
            script=_capacity_rejected_review(),
        ),
        ledger=LedgerViews.build(InMemoryLedgerRepository(None)),
        jobs=FakeJobRepository(),
        clock=FixedClock(),
        capacity_backoff=timedelta(minutes=17),
    )

    outcome = await handle_leased(
        handler, _job(requirement={"implementer_engine_id": "claudeloop"})
    )

    assert isinstance(outcome, Defer)
    assert outcome.retry_at == FixedClock().now() + timedelta(minutes=17)


async def test_a_review_past_its_wall_clock_limit_fails_as_the_reviewers(tmp_path: Path) -> None:
    from datetime import timedelta

    from tests.application.test_build_implement_handler import (
        _HangingEngine,
    )

    handler = BuildVerifyHandler(
        worktrees=InMemoryWorktrees(tmp_path),
        gates=ScriptedGateRunner(),
        reviewer=_HangingEngine(
            descriptor=ClaudeloopLocalDescriptors.CODEXLOOP, base_dir=tmp_path / "engine"
        ),
        ledger=LedgerViews.build(InMemoryLedgerRepository(None)),
        jobs=FakeJobRepository(),
        clock=FixedClock(),
        run_deadline=timedelta(milliseconds=50),
    )

    outcome = await handle_leased(
        handler, _job(requirement={"implementer_engine_id": "claudeloop"})
    )

    assert isinstance(outcome, Failure)
    assert outcome.failure_class is FailureClass.ENGINE
    assert "codexloop" in outcome.detail
    assert "wall-clock limit" in outcome.detail


# ── a repair that cannot change the failure parks instead of repairing again ─


NEXT_MISSING = (
    "Error: Could not find the Next.js package (next/package.json)\n"
    "Resolved from: /Users/adam/git/portfolio/.vibey/worktrees/d77e39c4/1/ws/src/app 12 ms"
)


def _raised_with_text(cycle: int, finding_id: str, text: str, *, at: datetime | None = None):  # type: ignore[no-untyped-def]
    from vibey.domain.engine.models.event_kind import EventKind

    event = _finding_event(cycle, EventKind.FINDING_RAISED, finding_id)
    payload = {"finding_id": finding_id, "text": text}
    return replace(event, payload=payload, produced_at=at or event.produced_at)


def _resolved(cycle: int, finding_id: str):  # type: ignore[no-untyped-def]
    from vibey.domain.engine.models.event_kind import EventKind

    return _finding_event(cycle, EventKind.FINDING_RESOLVED, finding_id)


def _handler_for(tmp_path: Path, history: list, *, stderr: str, gates=None, ledger=None, jobs=None):  # type: ignore[no-untyped-def]
    from vibey.application.engine.models.verify_repair_policy import VerifyRepairPolicy

    class _Reader:
        async def all_for_project(self, project_id):  # type: ignore[no-untyped-def]
            return tuple(history)

    class _Clock:
        def now(self):  # type: ignore[no-untyped-def]
            return datetime(2026, 8, 19, tzinfo=UTC)

    return BuildVerifyHandler(
        worktrees=InMemoryWorktrees(tmp_path),
        gates=ScriptedGateRunner(default=GateResult(1, "", stderr)),
        reviewer=ScriptedEngine(
            descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP, base_dir=tmp_path / "r"
        ),
        ledger=LedgerViews.build(ledger if ledger is not None else InMemoryLedgerRepository(None)),
        jobs=jobs if jobs is not None else FakeJobRepository(),
        clock=FixedClock(),
        repair=VerifyRepairPolicy(
            ledger_reader=_Reader(),
            clock=_Clock(),
            backoff=timedelta(minutes=10),
            gates=gates,
            max_rounds=9,
        ),
    )


async def _failure_text(tmp_path: Path, stderr: str) -> str:
    """The text this handler records for a gate failure, so the tests need not guess it."""
    ledger = InMemoryLedgerRepository(None)
    await handle_leased(_handler_for(tmp_path, [], stderr=stderr, ledger=ledger), _job())
    (raised,) = [e for e in ledger.events if e.kind == "FindingRaised"]
    return str(raised.payload["text"])


def _unchanged_history(job, text: str, count: int = 2):  # type: ignore[no-untyped-def]
    history = []
    for index in range(count):
        finding_id = f"f_verify_item-1_{index:08d}"
        # The same failure in a worktree with a different path and different numbers.
        varied = text.replace("d77e39c4", f"{index:08x}").replace("12 ms", f"{index + 30} ms")
        history.append(_raised_with_text(job.cycle, finding_id, varied))
        history.append(_resolved(job.cycle, finding_id))
    return history


async def test_a_failure_two_repairs_left_unchanged_parks_instead_of_repairing_again(
    tmp_path: Path,
) -> None:
    from vibey.application.engine.models.park import Park

    job = _job()
    text = await _failure_text(tmp_path, NEXT_MISSING)
    ledger, jobs = InMemoryLedgerRepository(None), FakeJobRepository()
    handler = _handler_for(
        tmp_path, _unchanged_history(job, text), stderr=NEXT_MISSING, ledger=ledger, jobs=jobs
    )

    outcome = await handle_leased(handler, job)

    assert isinstance(outcome, Park)
    assert outcome.request.kind == "repair_not_converging"
    assert "failed verification the same way 3 times running" in outcome.request.prompt
    assert "Could not find the Next.js package" in outcome.request.prompt
    # The third identical repair was not started.
    assert not [e for e in ledger.events if e.kind == "FindingRaised"]
    assert jobs._jobs == {}


async def test_a_failure_that_keeps_changing_is_still_repaired(tmp_path: Path) -> None:
    from vibey.application.engine.models.defer import Defer

    job = _job()
    text = await _failure_text(tmp_path, NEXT_MISSING)
    history = _unchanged_history(job, text, count=1) + [
        _raised_with_text(job.cycle, "f_verify_item-1_00000009", "lint: 3 errors"),
        _resolved(job.cycle, "f_verify_item-1_00000009"),
    ]
    ledger = InMemoryLedgerRepository(None)
    handler = _handler_for(tmp_path, history, stderr=NEXT_MISSING, ledger=ledger)

    outcome = await handle_leased(handler, job)

    assert isinstance(outcome, Defer) and "repair" in outcome.detail
    assert [e for e in ledger.events if e.kind == "FindingRaised"]


async def test_one_unchanged_repair_is_not_yet_a_reason_to_stop(tmp_path: Path) -> None:
    from vibey.application.engine.models.defer import Defer

    job = _job()
    text = await _failure_text(tmp_path, NEXT_MISSING)
    handler = _handler_for(tmp_path, _unchanged_history(job, text, count=1), stderr=NEXT_MISSING)

    assert isinstance(await handle_leased(handler, job), Defer)


async def test_a_persons_answer_gives_the_item_a_fresh_count(tmp_path: Path) -> None:
    """After someone has looked (and fixed the environment), what was raised before their answer
    is not held against the item; two more unchanged repairs are needed to park again."""
    from tests.application.fakes import FakeHumanGateRepository
    from vibey.application.engine.models.defer import Defer
    from vibey.application.engine.models.park import Park

    job = _job()
    text = await _failure_text(tmp_path, NEXT_MISSING)
    history = _unchanged_history(job, text)
    gates = FakeHumanGateRepository()

    parked = await handle_leased(
        _handler_for(tmp_path, history, stderr=NEXT_MISSING, gates=gates), job
    )
    assert isinstance(parked, Park) and parked.request.kind == "repair_not_converging"

    gate = await gates.raise_gate(job.project_id, job.id, parked.request)
    await gates.answer(gate.gate_id, answer={}, answered_by="operator")

    resumed = await handle_leased(
        _handler_for(tmp_path, history, stderr=NEXT_MISSING, gates=gates), job
    )

    assert isinstance(resumed, Defer) and "repair" in resumed.detail


async def test_findings_with_no_recorded_text_never_count_as_unchanged(tmp_path: Path) -> None:
    from vibey.application.engine.models.park import Park

    job = _job()
    history = []
    for index in range(2):
        finding_id = f"f_verify_item-1_{index:08d}"
        history.append(_raised_with_text(job.cycle, finding_id, ""))
        history.append(_resolved(job.cycle, finding_id))
    outcome = await handle_leased(_handler_for(tmp_path, history, stderr=""), job)

    assert not (isinstance(outcome, Park) and outcome.request.kind == "repair_not_converging")


async def test_the_review_session_asks_for_the_isolation_the_project_configured(
    tmp_path: Path,
) -> None:
    from vibey.domain.engine.models.isolation_level import IsolationLevel

    class Recording(ScriptedEngine):
        seen: list[IsolationLevel] = []  # noqa: RUF012

        async def start(self, spec):  # type: ignore[no-untyped-def]
            self.seen.append(spec.isolation)
            return await super().start(spec)

    reviewer = Recording(
        descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP, base_dir=tmp_path / "engine"
    )
    jobs = FakeJobRepository()
    handler = BuildVerifyHandler(
        worktrees=InMemoryWorktrees(tmp_path),
        gates=ScriptedGateRunner(),
        reviewer=reviewer,
        ledger=LedgerViews.build(InMemoryLedgerRepository(None)),
        jobs=jobs,
        clock=FixedClock(),
        isolation=IsolationLevel.CONTAINER,
    )
    job = _job()
    jobs.seed_leased(job)
    await handle_leased(handler, job)
    assert Recording.seen == [IsolationLevel.CONTAINER]


async def test_a_rejected_verify_run_is_measured_rejected(tmp_path: Path) -> None:
    now = datetime(2026, 1, 1, tzinfo=UTC).isoformat()
    reviewer = ScriptedEngine(
        descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP,
        base_dir=tmp_path / "engine",
        script=[
            {"kind": "SessionSeeded", "at": now, "payload": {"seed_digest": "d1"}},
            {
                "kind": "CapacityRejected",
                "at": now,
                "payload": {"capacity_state": "credits_exhausted"},
            },
        ],
    )
    measurements = InMemoryMeasurements()
    handler = BuildVerifyHandler(
        worktrees=InMemoryWorktrees(tmp_path),
        gates=ScriptedGateRunner(),
        reviewer=reviewer,
        ledger=LedgerViews.build(InMemoryLedgerRepository(None)),
        jobs=FakeJobRepository(),
        clock=FixedClock(),
        measurements=measurements,
    )

    outcome = await handle_leased(handler, _job())

    assert isinstance(outcome, Defer)
    (run,) = measurements.of(SubjectKind.LOOP)
    assert run.outcome is MeasuredOutcome.REJECTED


async def test_the_review_run_carries_its_job_identity(tmp_path: Path) -> None:
    specs = []

    class _SpecCapturingReviewer(ScriptedEngine):
        async def start(self, spec):  # type: ignore[no-untyped-def]
            specs.append(spec)
            return await super().start(spec)

    reviewer = _SpecCapturingReviewer(
        descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP, base_dir=tmp_path / "engine"
    )
    jobs = FakeJobRepository()
    handler = BuildVerifyHandler(
        worktrees=InMemoryWorktrees(tmp_path),
        gates=ScriptedGateRunner(),
        reviewer=reviewer,
        ledger=LedgerViews.build(InMemoryLedgerRepository(None)),
        jobs=jobs,
        clock=FixedClock(),
    )
    job = replace(
        make_job(uuid4()),
        kind="build.verify",
        work_item_id="item-1",
        attempts=2,
        payload={"verification": {"commands": [], "criteria_checked": ["ac-1"]}},
        requirement={"implementer_engine_id": "qwenloop"},
    )
    jobs.seed_leased(job)

    await handle_leased(handler, job)

    assert [(spec.supersede_key, spec.attempt) for spec in specs] == [(str(job.id), 2)]


# ── every verify attempt records its CDD distance and trajectory (#497) ──────

_TWO_CRITERIA = ("AC-1", "AC-2")


def _two_criteria_job(**overrides: object):  # type: ignore[no-untyped-def]
    return _job(
        payload={
            "verification": {
                "commands": ("pytest",),
                "criteria_checked": _TWO_CRITERIA,
            }
        },
        requirement={"implementer_engine_id": "qwenloop"},
        **overrides,
    )


def _trajectory_handler(  # type: ignore[no-untyped-def]
    tmp_path: Path,
    ledger: InMemoryLedgerRepository,
    *,
    gates=None,
    repair: bool = True,
    script=None,
    engine=None,
    **extra: object,
) -> BuildVerifyHandler:
    from vibey.application.engine.models.verify_repair_policy import VerifyRepairPolicy

    reviewer = engine or ScriptedEngine(
        descriptor=ClaudeloopLocalDescriptors.CODEXLOOP,
        base_dir=tmp_path / "engine",
        script=script,
    )
    policy = (
        VerifyRepairPolicy(ledger_reader=ledger, clock=FixedClock(), backoff=timedelta(minutes=10))
        if repair
        else None
    )
    return BuildVerifyHandler(
        worktrees=InMemoryWorktrees(tmp_path),
        gates=gates or ScriptedGateRunner(),
        reviewer=reviewer,
        ledger=LedgerViews.build(ledger),
        jobs=FakeJobRepository(),
        clock=FixedClock(),
        repair=policy,
        **extra,  # type: ignore[arg-type]
    )


def _trajectories(ledger: InMemoryLedgerRepository) -> list[dict[str, object]]:
    return [dict(e.payload) for e in ledger.events if e.kind == "TrajectoryRecorded"]


def _rejecting_review() -> list[dict[str, object]]:
    now = datetime(2026, 1, 1, tzinfo=UTC).isoformat()
    return [
        {"kind": "SessionSeeded", "at": now, "payload": {"seed_digest": "d1"}},
        {
            "kind": "VerdictRendered",
            "at": now,
            "payload": {"complete": False, "remaining_work": ["x"], "summary": "no"},
        },
    ]


def _failing_gate() -> ScriptedGateRunner:
    return ScriptedGateRunner(default=GateResult(1, "", "boom"))


async def test_a_failing_gate_records_a_neutral_first_trajectory(tmp_path: Path) -> None:
    ledger = InMemoryLedgerRepository(None)
    job = _two_criteria_job()

    await handle_leased(_trajectory_handler(tmp_path, ledger, gates=_failing_gate()), job)

    assert _trajectories(ledger) == [
        {
            "work_item_id": "item-1",
            "scope": "item",
            "distance": {
                "unverified_criteria": 2,
                "failing_checks": 1,
                "unresolved_blockers": 0,
                "unrelated_changes": None,
            },
            "known_total": 3,
            "unknowns": 1,
            "previous": None,
            "trajectory": "neutral",
        }
    ]


async def test_an_approved_repair_records_a_converging_trajectory(tmp_path: Path) -> None:
    ledger = InMemoryLedgerRepository(None)
    job = _two_criteria_job()
    await handle_leased(_trajectory_handler(tmp_path, ledger, gates=_failing_gate()), job)

    outcome = await handle_leased(_trajectory_handler(tmp_path, ledger), job)

    assert isinstance(outcome, Success)
    first, second = _trajectories(ledger)
    assert second["distance"] == {
        "unverified_criteria": 0,
        "failing_checks": 0,
        "unresolved_blockers": 0,
        "unrelated_changes": None,
    }
    assert second["previous"] == first["distance"]
    assert second["trajectory"] == "converging"


async def test_a_rejected_review_after_approval_records_diverging(tmp_path: Path) -> None:
    ledger = InMemoryLedgerRepository(None)
    job = _two_criteria_job()
    await handle_leased(_trajectory_handler(tmp_path, ledger), job)

    outcome = await handle_leased(
        _trajectory_handler(tmp_path, ledger, script=_rejecting_review()), job
    )

    assert isinstance(outcome, Failure)
    last = _trajectories(ledger)[-1]
    assert last["distance"] == {
        "unverified_criteria": 2,
        "failing_checks": 0,
        "unresolved_blockers": 0,
        "unrelated_changes": None,
    }
    assert last["trajectory"] == "diverging"


async def test_without_a_repair_policy_blockers_and_previous_are_unknown(tmp_path: Path) -> None:
    ledger = InMemoryLedgerRepository(None)
    job = _two_criteria_job()
    await handle_leased(
        _trajectory_handler(tmp_path, ledger, gates=_failing_gate(), repair=False), job
    )
    await handle_leased(_trajectory_handler(tmp_path, ledger, repair=False), job)

    failed, approved = _trajectories(ledger)
    assert failed["distance"]["unresolved_blockers"] is None  # type: ignore[index]
    assert approved["distance"]["unresolved_blockers"] is None  # type: ignore[index]
    assert approved["previous"] is None
    assert approved["trajectory"] == "neutral"


async def test_a_capacity_rejection_records_no_trajectory(tmp_path: Path) -> None:
    from vibey.application.engine.models.defer import Defer

    ledger = InMemoryLedgerRepository(None)

    outcome = await handle_leased(
        _trajectory_handler(tmp_path, ledger, script=_capacity_rejected_review()),
        _two_criteria_job(),
    )

    assert isinstance(outcome, Defer) and outcome.capacity
    assert _trajectories(ledger) == []


async def test_a_review_past_its_deadline_records_nothing(tmp_path: Path) -> None:
    from tests.application.test_build_implement_handler import _HangingEngine

    ledger = InMemoryLedgerRepository(None)
    engine = _HangingEngine(
        descriptor=ClaudeloopLocalDescriptors.CODEXLOOP, base_dir=tmp_path / "engine"
    )

    await handle_leased(
        _trajectory_handler(
            tmp_path, ledger, engine=engine, run_deadline=timedelta(milliseconds=50)
        ),
        _two_criteria_job(),
    )

    assert _trajectories(ledger) == []


async def test_a_misconfiguration_park_records_nothing(tmp_path: Path) -> None:
    from vibey.application.engine.models.park import Park

    ledger = InMemoryLedgerRepository(None)
    engine = ScriptedEngine(
        descriptor=ClaudeloopLocalDescriptors.claudeloop_local(),
        base_dir=tmp_path / "engine",
        script=[
            {
                "kind": "SessionSeeded",
                "at": datetime(2026, 1, 1, tzinfo=UTC).isoformat(),
                "payload": {"seed_digest": "d1"},
            }
        ],
        exit_code_script=[78],
    )

    outcome = await handle_leased(_trajectory_handler(tmp_path, ledger, engine=engine), _job())

    assert isinstance(outcome, Park)
    assert _trajectories(ledger) == []


async def test_wrong_kind_missing_criteria_and_self_review_record_nothing(tmp_path: Path) -> None:
    ledger = InMemoryLedgerRepository(None)
    handler = _trajectory_handler(tmp_path, ledger)
    failing = _trajectory_handler(tmp_path, ledger, gates=_failing_gate())
    no_criteria = _job(
        payload={"verification": {"commands": ("pytest",)}},
        requirement={"implementer_engine_id": "claudeloop"},
    )

    await handle_leased(handler, _job(kind="build.implement"))
    await handle_leased(handler, _job(requirement={"implementer_engine_id": "codexloop"}))
    await handle_leased(handler, no_criteria)
    await handle_leased(failing, no_criteria)

    assert _trajectories(ledger) == []


async def test_the_classifier_is_an_injected_seam(tmp_path: Path) -> None:
    from vibey.domain.engine.models.trajectory import Trajectory
    from vibey.domain.engine.services.cdd_distance import CddDistance

    class _AlwaysDiverging:
        def classify(self, previous: CddDistance | None, current: CddDistance) -> Trajectory:
            return Trajectory.DIVERGING

    ledger = InMemoryLedgerRepository(None)

    await handle_leased(
        _trajectory_handler(tmp_path, ledger, trajectories=_AlwaysDiverging()),
        _two_criteria_job(),
    )

    assert [t["trajectory"] for t in _trajectories(ledger)] == ["diverging"]


def _recorded(job, item: str, distance: object, *, cycle: int | None = None):  # type: ignore[no-untyped-def]
    from vibey.domain.engine.models.event_kind import EventKind

    event = _finding_event(
        job.cycle if cycle is None else cycle, EventKind.TRAJECTORY_RECORDED, "x"
    )
    payload: dict[str, object] = {"work_item_id": item}
    if distance is not None:
        payload["distance"] = distance
    return replace(event, payload=payload)


async def test_previous_ignores_other_cycles_items_and_unreadable_distances(
    tmp_path: Path,
) -> None:
    job = _two_criteria_job()
    zero = {name: 0 for name in ("unverified_criteria", "failing_checks")}
    good = {**zero, "unresolved_blockers": 0, "unrelated_changes": None}
    history = [
        _recorded(job, "item-1", good, cycle=job.cycle + 1),
        _recorded(job, "item-2", good),
        _recorded(job, "item-1", None),
        _recorded(job, "item-1", "not a mapping"),
        _recorded(job, "item-1", {"failing_checks": 1}),
        replace(_recorded(job, "item-1", good), kind="SomeLaterKind"),
    ]
    ledger = InMemoryLedgerRepository(None)
    handler = _handler_for(tmp_path, history, stderr="boom", ledger=ledger)

    await handle_leased(handler, job)

    assert _trajectories(ledger)[0]["previous"] is None


async def test_the_last_trajectory_for_the_item_is_the_previous_one(tmp_path: Path) -> None:
    job = _two_criteria_job()
    older = {
        "unverified_criteria": 9,
        "failing_checks": 9,
        "unresolved_blockers": 9,
        "unrelated_changes": None,
    }
    newer = {**older, "failing_checks": 1}
    ledger = InMemoryLedgerRepository(None)
    handler = _handler_for(
        tmp_path,
        [_recorded(job, "item-1", older), _recorded(job, "item-1", newer)],
        stderr="boom",
        ledger=ledger,
    )

    await handle_leased(handler, job)

    assert _trajectories(ledger)[0]["previous"] == newer


async def test_a_redelivery_records_the_same_iteration_once(tmp_path: Path) -> None:
    """The first delivery raised a finding for this failure; the second must not count it
    as a separate blocker, nor restate the iteration as a new one."""
    ledger = InMemoryLedgerRepository(None)
    job = _two_criteria_job()

    await handle_leased(_trajectory_handler(tmp_path, ledger, gates=_failing_gate()), job)
    await handle_leased(_trajectory_handler(tmp_path, ledger, gates=_failing_gate()), job)

    assert len(_trajectories(ledger)) == 1


async def test_another_job_failing_the_same_way_is_its_own_iteration(tmp_path: Path) -> None:
    ledger = InMemoryLedgerRepository(None)

    await handle_leased(
        _trajectory_handler(tmp_path, ledger, gates=_failing_gate()), _two_criteria_job()
    )
    first = _two_criteria_job()
    second = replace(first, project_id=ledger.events[0].project_id)
    await handle_leased(_trajectory_handler(tmp_path, ledger, gates=_failing_gate()), second)

    records = _trajectories(ledger)
    assert len(records) == 2
    assert records[1]["distance"]["unresolved_blockers"] == 1  # type: ignore[index]
    assert records[1]["trajectory"] == "diverging"


class _Committed:
    """Implements `BuildCheckpointInterface` over work already committed on the branch."""

    def __init__(self, diff: str | None, *, untracked: Sequence[tuple[str, ...]] = ()) -> None:
        self._diff = diff
        self._untracked = list(untracked)
        self.discarded: list[tuple[str, ...]] = []

    async def untracked(self, worktree_path: Path) -> tuple[str, ...]:
        return self._untracked.pop(0) if self._untracked else ()

    async def discard(self, worktree_path: Path, paths: Sequence[str]) -> None:
        self.discarded.append(tuple(paths))

    async def commit(self, worktree_path: Path, message: str) -> str | None:
        return None

    async def changes(self, worktree_path: Path) -> tuple[str, ...] | None:
        return ("src/a.py", "setup.cfg", "docs/x/y.md")

    async def diff(self, worktree_path: Path) -> str | None:
        return self._diff


@pytest.mark.parametrize(
    ("hints", "undeclared"),
    [(["src/a.py", "docs/"], "setup.cfg"), ([], None), ("src", None)],
)
async def test_the_reviewer_is_given_the_committed_diff_and_the_undeclared_files(
    tmp_path: Path, hints: object, undeclared: str | None
) -> None:
    class _Reviewer(ScriptedEngine):
        prompt = ""

        async def start(self, spec):  # type: ignore[no-untyped-def]
            self.prompt = spec.prompt
            return await super().start(spec)

    reviewer = _Reviewer(
        descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP, base_dir=tmp_path / "engine"
    )
    gates = ScriptedGateRunner()
    jobs = FakeJobRepository()
    handler = BuildVerifyHandler(
        worktrees=InMemoryWorktrees(tmp_path),
        gates=gates,
        reviewer=reviewer,
        ledger=LedgerViews.build(InMemoryLedgerRepository(None)),
        jobs=jobs,
        clock=FixedClock(),
        checkpoint=_Committed("+built"),
    )
    job = _job()
    payload = {**job.payload, "files_touched_hint": hints}
    job = replace(job, payload=payload)
    jobs.seed_leased(job)

    assert isinstance(await handle_leased(handler, job), Success)

    assert "Diff:\n+built" in reviewer.prompt
    assert gates.argvs == [("pytest",)]
    line = f"did not declare: {undeclared}\n"
    assert (line in reviewer.prompt) is (undeclared is not None)


async def test_without_a_recorded_base_the_uncommitted_diff_is_reviewed(tmp_path: Path) -> None:
    gates = ScriptedGateRunner()
    jobs = FakeJobRepository()
    handler = BuildVerifyHandler(
        worktrees=InMemoryWorktrees(tmp_path),
        gates=gates,
        reviewer=ScriptedEngine(
            descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP, base_dir=tmp_path / "engine"
        ),
        ledger=LedgerViews.build(InMemoryLedgerRepository(None)),
        jobs=jobs,
        clock=FixedClock(),
        checkpoint=_Committed(None),
    )
    job = _job()
    jobs.seed_leased(job)

    await handle_leased(handler, job)

    assert gates.argvs[-1] == ("git", "diff", "HEAD")


@pytest.mark.parametrize("failure", [None, GateResult(2, "", "npm: lockfile out of date")])
async def test_a_runners_setup_runs_in_its_directory_before_its_gate(
    tmp_path: Path, failure: GateResult | None
) -> None:
    declared = DeclaredRunner.from_config(
        {
            "gates": {
                "runners": [
                    {
                        "area": "mobile",
                        "test_command": "npx jest",
                        "working_directory": "mobile",
                        "setup": "npm ci",
                    }
                ]
            }
        }
    )
    (InMemoryWorktrees(tmp_path).path_for("item-1") / "mobile").mkdir(parents=True)
    gates, setup, jobs = ScriptedGateRunner(), ScriptedCheckoutSetup(failure), FakeJobRepository()
    handler = BuildVerifyHandler(
        declared=declared,
        setup=setup,
        worktrees=InMemoryWorktrees(tmp_path),
        gates=gates,
        reviewer=ScriptedEngine(
            descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP, base_dir=tmp_path / "engine"
        ),
        ledger=LedgerViews.build(InMemoryLedgerRepository(None)),
        jobs=jobs,
        clock=FixedClock(),
    )
    job = _job(
        payload={"verification": {"commands": ("npx jest a",), "criteria_checked": ("AC-1",)}}
    )
    jobs.seed_leased(job)

    outcome = await handle_leased(handler, job)

    directory = InMemoryWorktrees(tmp_path).path_for("item-1") / "mobile"
    assert setup.calls == [(directory, "npm ci")]
    if failure is None:
        assert isinstance(outcome, Success)
        assert gates.argvs[0] == ("npx", "jest", "a")
    else:
        assert isinstance(outcome, Failure)
        assert "lockfile out of date" in outcome.detail
        assert gates.argvs == []


async def test_the_review_is_told_the_gates_passed_and_its_scratch_files_go(
    tmp_path: Path,
) -> None:
    class _Reviewer(ScriptedEngine):
        prompt = ""

        async def start(self, spec: RunSpec):  # type: ignore[no-untyped-def]
            type(self).prompt = spec.prompt
            return await super().start(spec)

    reviewer = _Reviewer(
        descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP, base_dir=tmp_path / "engine"
    )
    checkpoint = _Committed(
        "+built", untracked=[("kept.txt",), ("kept.txt", "probe_test.py", ".claudeloop/run")]
    )
    jobs = FakeJobRepository()
    handler = BuildVerifyHandler(
        worktrees=InMemoryWorktrees(tmp_path),
        gates=ScriptedGateRunner(),
        reviewer=reviewer,
        ledger=LedgerViews.build(InMemoryLedgerRepository(None)),
        jobs=jobs,
        clock=FixedClock(),
        checkpoint=checkpoint,
    )
    job = _job()
    jobs.seed_leased(job)

    assert isinstance(await handle_leased(handler, job), Success)

    assert "These checks already ran and passed: `pytest`" in _Reviewer.prompt
    assert "background" in _Reviewer.prompt
    assert checkpoint.discarded == [("probe_test.py",)]


async def test_a_superseded_verify_runs_no_gate_and_no_review(tmp_path: Path) -> None:
    """The leftover of a repair: its item is integrated and its worktree retired."""
    gates = ScriptedGateRunner()
    job = _job()
    integrate = replace(
        make_job(job.project_id, kind="build.integrate", state=JobState.SUCCEEDED),
        work_item_id="item-1",
        created_at=job.created_at + timedelta(minutes=1),
    )
    jobs = FakeJobRepository([job, integrate])
    handler = BuildVerifyHandler(
        worktrees=InMemoryWorktrees(tmp_path),
        gates=gates,
        reviewer=ScriptedEngine(
            descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP, base_dir=tmp_path / "engine"
        ),
        ledger=LedgerViews.build(InMemoryLedgerRepository(None)),
        jobs=jobs,
        clock=FixedClock(),
    )

    outcome = await handle_leased(handler, job)

    assert outcome == Success(
        {"work_item_id": "item-1", "superseded": "the item is already integrated"}
    )
    assert gates.argvs == []


async def test_services_that_cannot_start_park_verify_without_a_repair(tmp_path: Path) -> None:
    from vibey.application.engine.models.park import Park

    services = ScriptedCheckoutServices(GateResult(1, "", "no database"))
    gates = ScriptedGateRunner()
    jobs = FakeJobRepository()
    handler = BuildVerifyHandler(
        services=services,
        worktrees=InMemoryWorktrees(tmp_path),
        gates=gates,
        reviewer=ScriptedEngine(
            descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP, base_dir=tmp_path / "engine"
        ),
        ledger=LedgerViews.build(InMemoryLedgerRepository(None)),
        jobs=jobs,
        clock=FixedClock(),
    )
    job = _job()
    jobs.seed_leased(job)

    outcome = await handle_leased(handler, job)

    assert isinstance(outcome, Park)
    assert outcome.request.kind == "gate_command_unstartable"
    assert gates.argvs == []
