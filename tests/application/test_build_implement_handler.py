# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
import re
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID, uuid4

import pytest

from tests.application.fakes import FakeJobRepository, handle_leased, make_job
from tests.fakes.build import InMemoryWorktrees, RecordingProvisioner, ScriptedSkillsContext
from tests.fakes.ledger import LedgerViews
from tests.fakes.ledger_repository import InMemoryLedgerRepository
from tests.fakes.measurement import InMemoryMeasurements
from vibey.application.engine.contracts.human_gate_request import HumanGateRequest
from vibey.application.engine.models.defer import Defer
from vibey.application.engine.models.failure import Failure
from vibey.application.engine.models.park import Park
from vibey.application.engine.models.rotation_seed import RotationSeed
from vibey.application.engine.models.skills_context_result import SkillsContextResult
from vibey.application.engine.models.success import Success
from vibey.application.engine.services.build_implement_handler import BuildImplementHandler
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.failure_class import FailureClass
from vibey.domain.engine.models.foreign_branch_refused import ForeignBranchRefused
from vibey.domain.engine.models.job_state import JobState
from vibey.domain.engine.models.measured_outcome import MeasuredOutcome
from vibey.domain.engine.models.subject_kind import SubjectKind
from vibey.domain.engine.services.job import Job
from vibey.infrastructure.engine.services.claudeloop_local_descriptors import (
    ClaudeloopLocalDescriptors,
)
from vibey.infrastructure.engine.services.scripted_engine import ScriptedEngine


class FixedClock:
    def now(self) -> datetime:
        return datetime(2026, 8, 14, tzinfo=UTC)


def _packet(mode: str, status: str = "ok") -> SkillsContextResult:
    return SkillsContextResult(
        mode=mode,
        status=status,
        markdown="# Vibey Skills Context Packet\n\nRetrieved guidance.\n",
        provenance={
            "mode": mode,
            "status": status,
            "skills_release": "2.17.0",
            "query_sha256": "query",
        },
    )


def _job(**overrides: object):  # type: ignore[no-untyped-def]
    job = replace(make_job(uuid4()), kind="build.implement", work_item_id="item-1", attempts=1)
    return replace(job, **overrides) if overrides else job


def _handler(
    tmp_path: Path, *, engine: ScriptedEngine, ledger: InMemoryLedgerRepository
) -> tuple[BuildImplementHandler, InMemoryWorktrees, RecordingProvisioner]:
    worktrees = InMemoryWorktrees(tmp_path)
    provisioner = RecordingProvisioner()
    handler = BuildImplementHandler(
        worktrees=worktrees,
        provisioner=provisioner,
        engine=engine,
        ledger=LedgerViews.build(ledger),
        jobs=FakeJobRepository(),
        clock=FixedClock(),
    )
    return handler, worktrees, provisioner


async def test_successful_run_provisions_and_records_events_and_succeeds(tmp_path: Path) -> None:
    engine = ScriptedEngine(
        descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP, base_dir=tmp_path / "engine"
    )
    ledger = InMemoryLedgerRepository(None)
    worktrees = InMemoryWorktrees(tmp_path)
    provisioner = RecordingProvisioner()
    jobs = FakeJobRepository()
    handler = BuildImplementHandler(
        worktrees=worktrees,
        provisioner=provisioner,
        engine=engine,
        ledger=LedgerViews.build(ledger),
        jobs=jobs,
        clock=FixedClock(),
    )

    job = _job(payload={"title": "do the thing", "verification": {}})
    jobs.seed_leased(job)  # the leased parent the follow-up depends on
    outcome = await handle_leased(handler, job)

    assert isinstance(outcome, Success)
    assert outcome.result["work_item_id"] == "item-1"
    assert worktrees.created == [("item-1", "HEAD")]
    assert [path for path, _ in provisioner.calls] == [tmp_path / "item-1"]
    assert any(event.kind == "VerdictRendered" for event in ledger.events)
    # A plain implement (not a repair) resolves nothing.
    assert not any(event.kind == "FindingResolved" for event in ledger.events)

    # The follow-up depends on this job, which is still leased, so it is not claimable
    # yet (as in Postgres); read it back by its kind.
    (enqueued,) = await jobs.list_for_cycle(job.project_id, cycle=job.cycle, kind="build.verify")
    assert enqueued.kind == "build.verify"
    assert jobs.dependencies[enqueued.id] == (job.id,)
    assert enqueued.work_item_id == "item-1"
    assert enqueued.requirement["implementer_engine_id"] == "claudeloop"


async def test_completed_repair_resolves_its_finding_so_reverify_can_count_rounds(
    tmp_path: Path,
) -> None:
    """A repair that lands but leaves gates failing must not livelock: the
    completed repair session closes its finding as a repair ticket, so the
    follow-up verify raises the next round instead of deferring forever
    behind "repair in flight" (the greeter4 live-validation finding)."""
    engine = ScriptedEngine(
        descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP, base_dir=tmp_path / "engine"
    )
    ledger = InMemoryLedgerRepository(None)
    handler, _, _ = _handler(tmp_path, engine=engine, ledger=ledger)

    job = _job(
        payload={
            "title": "fix the gates",
            "repair_finding_id": "f_verify_item-1_deadbeef",
            "repair_detail": "pytest exited 1",
        }
    )
    outcome = await handle_leased(handler, job)

    assert isinstance(outcome, Success)
    resolved = [event for event in ledger.events if event.kind == "FindingResolved"]
    assert len(resolved) == 1
    assert resolved[0].payload["finding_id"] == "f_verify_item-1_deadbeef"
    assert "awaiting re-verification" in str(resolved[0].payload["resolution"])


async def test_a_foreign_branch_parks_for_a_person_before_any_engine_session(
    tmp_path: Path,
) -> None:
    """The live defect: BUILD built on another project's `vibey/1/ws`. A branch the project
    cannot prove is its own parks the job at once with the precise reason -- no engine
    session, no provisioning, no retry that would only refuse again."""
    engine = ScriptedEngine(
        descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP, base_dir=tmp_path / "engine"
    )
    ledger = InMemoryLedgerRepository(None)
    provisioner = RecordingProvisioner()
    jobs = FakeJobRepository()
    handler = BuildImplementHandler(
        worktrees=InMemoryWorktrees(
            tmp_path,
            refuse=ForeignBranchRefused("vibey/1/ws", "p", "it records no creating project"),
        ),
        provisioner=provisioner,
        engine=engine,
        ledger=LedgerViews.build(ledger),
        jobs=jobs,
        clock=FixedClock(),
    )

    outcome = await handle_leased(handler, _job(payload={"base_ref": "vibey/1/integration"}))

    assert isinstance(outcome, Park)
    assert outcome.request.kind == Job.FOREIGN_BRANCH_GATE_KIND
    assert "refusing branch 'vibey/1/ws'" in outcome.request.prompt
    assert "records no creating project" in outcome.request.prompt
    assert provisioner.calls == []
    assert not ledger.events
    assert jobs._jobs == {}


async def test_rejects_wrong_kind_and_missing_work_item_id() -> None:
    engine = ScriptedEngine(
        descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP, base_dir=Path("/tmp/unused")
    )
    handler, _, _ = _handler(
        Path("/tmp/unused"), engine=engine, ledger=InMemoryLedgerRepository(None)
    )

    wrong_kind = replace(make_job(uuid4()), kind="build.decompose")
    assert await handle_leased(handler, wrong_kind) == Failure(
        FailureClass.VIBEY, "expected build.implement job"
    )
    missing_item = replace(make_job(uuid4()), kind="build.implement", work_item_id=None)
    assert await handle_leased(handler, missing_item) == Failure(
        FailureClass.VIBEY, "build.implement job is missing work_item_id"
    )


async def test_escalation_ladder_exhausted_parks_for_a_human_gate(tmp_path: Path) -> None:
    engine = ScriptedEngine(
        descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP, base_dir=tmp_path / "engine"
    )
    handler, _, _ = _handler(tmp_path, engine=engine, ledger=InMemoryLedgerRepository(None))

    outcome = await handle_leased(handler, _job(attempts=8))

    assert isinstance(outcome, Park)
    assert "item-1" in outcome.request.prompt
    assert "8 attempts" in outcome.request.prompt


async def test_capacity_rejected_event_defers_the_job(tmp_path: Path) -> None:
    now = datetime(2026, 1, 1, tzinfo=UTC).isoformat()
    engine = ScriptedEngine(
        descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP,
        base_dir=tmp_path / "engine",
        script=[
            {"kind": "SessionSeeded", "at": now, "payload": {"seed_digest": "d1"}},
            {
                "kind": "CapacityRejected",
                "at": now,
                "payload": {"capacity_state": "CreditsExhausted", "can_purchase": True},
            },
        ],
    )
    ledger = InMemoryLedgerRepository(None)
    handler, _, _ = _handler(tmp_path, engine=engine, ledger=ledger)

    outcome = await handle_leased(handler, _job())

    assert isinstance(outcome, Defer)
    assert outcome.retry_at == FixedClock().now() + timedelta(minutes=5)
    assert "capacity rejection" in outcome.detail
    assert any(event.kind == "CapacityRejected" for event in ledger.events)


@pytest.mark.parametrize("attempt", [3, 5])
async def test_forced_rotation_rejects_same_engine(tmp_path: Path, attempt: int) -> None:
    """At attempts 3 and 5 the effort tier crosses a boundary, so forces_rotation
    is True.  The handler must reject execution if the injected engine matches the
    previous attempt's engine."""
    engine = ScriptedEngine(
        descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP, base_dir=tmp_path / "engine"
    )
    handler, _, _ = _handler(tmp_path, engine=engine, ledger=InMemoryLedgerRepository(None))

    job = _job(
        attempts=attempt,
        payload={"title": "t", "previous_engine_id": "claudeloop"},
    )
    outcome = await handle_leased(handler, job)

    assert isinstance(outcome, Failure)
    assert outcome.failure_class is FailureClass.VIBEY
    assert "rotation" in outcome.detail.lower()


@pytest.mark.parametrize("attempt", [3, 5])
async def test_forced_rotation_allows_different_engine(tmp_path: Path, attempt: int) -> None:
    """At rotation-forcing attempts, a *different* engine proceeds normally."""
    engine = ScriptedEngine(
        descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP, base_dir=tmp_path / "engine"
    )
    ledger = InMemoryLedgerRepository(None)
    handler, _, _ = _handler(tmp_path, engine=engine, ledger=ledger)

    job = _job(
        attempts=attempt,
        payload={"title": "t", "previous_engine_id": "codexloop"},
    )
    outcome = await handle_leased(handler, job)

    assert isinstance(outcome, Success)


@pytest.mark.parametrize("attempt", [1, 2, 4, 6])
async def test_no_forced_rotation_at_non_crossing_attempts(tmp_path: Path, attempt: int) -> None:
    """At attempts where effort does NOT cross a tier, same engine is fine."""
    engine = ScriptedEngine(
        descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP, base_dir=tmp_path / "engine"
    )
    ledger = InMemoryLedgerRepository(None)
    handler, _, _ = _handler(tmp_path, engine=engine, ledger=ledger)

    job = _job(
        attempts=attempt,
        payload={"title": "t", "previous_engine_id": "claudeloop"},
    )
    outcome = await handle_leased(handler, job)

    is_rotation_failure = (
        isinstance(outcome, Failure)
        and outcome.failure_class is FailureClass.VIBEY
        and "rotation" in outcome.detail.lower()
    )
    assert not is_rotation_failure


async def test_budget_exceeded_parks_before_escalation(tmp_path: Path) -> None:
    """When the projected cost of an escalated attempt would exceed the budget,
    the handler must park for a human gate instead of proceeding."""
    from vibey.domain.engine.services.budget_ledger import BudgetLedger as BudgetLedgerDC

    class FixedBudgetSource:
        def __init__(self, ledger: BudgetLedgerDC) -> None:
            self._ledger = ledger

        async def current(self, project_id: object, cycle: int) -> BudgetLedgerDC:
            return self._ledger

    engine = ScriptedEngine(
        descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP, base_dir=tmp_path / "engine"
    )
    budget = BudgetLedgerDC(turns_spent=0, dollars_spent=9.50, max_turns=None, max_dollars=10.0)
    worktrees = InMemoryWorktrees(tmp_path)
    provisioner = RecordingProvisioner()
    handler = BuildImplementHandler(
        worktrees=worktrees,
        provisioner=provisioner,
        engine=engine,
        ledger=LedgerViews.build(InMemoryLedgerRepository(None)),
        jobs=FakeJobRepository(),
        clock=FixedClock(),
        budget_source=FixedBudgetSource(budget),
    )

    job = _job(
        attempts=2,
        payload={"title": "t", "projected_cost_per_attempt": 1.00},
    )
    outcome = await handle_leased(handler, job)

    assert isinstance(outcome, Park)
    assert "budget" in outcome.request.prompt.lower()


async def test_budget_at_exact_cap_is_allowed(tmp_path: Path) -> None:
    """An escalation that lands exactly at the cap is allowed."""
    from vibey.domain.engine.services.budget_ledger import BudgetLedger as BudgetLedgerDC

    class FixedBudgetSource:
        def __init__(self, ledger: BudgetLedgerDC) -> None:
            self._ledger = ledger

        async def current(self, project_id: object, cycle: int) -> BudgetLedgerDC:
            return self._ledger

    engine = ScriptedEngine(
        descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP, base_dir=tmp_path / "engine"
    )
    budget = BudgetLedgerDC(turns_spent=0, dollars_spent=9.00, max_turns=None, max_dollars=10.0)
    worktrees = InMemoryWorktrees(tmp_path)
    provisioner = RecordingProvisioner()
    handler = BuildImplementHandler(
        worktrees=worktrees,
        provisioner=provisioner,
        engine=engine,
        ledger=LedgerViews.build(InMemoryLedgerRepository(None)),
        jobs=FakeJobRepository(),
        clock=FixedClock(),
        budget_source=FixedBudgetSource(budget),
    )

    job = _job(
        attempts=2,
        payload={"title": "t", "projected_cost_per_attempt": 1.00},
    )
    outcome = await handle_leased(handler, job)

    assert isinstance(outcome, Success)


async def test_no_budget_source_skips_check(tmp_path: Path) -> None:
    """When no budget source is provided, the handler proceeds normally."""
    engine = ScriptedEngine(
        descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP, base_dir=tmp_path / "engine"
    )
    handler, _, _ = _handler(tmp_path, engine=engine, ledger=InMemoryLedgerRepository(None))

    job = _job(
        attempts=2,
        payload={"title": "t", "projected_cost_per_attempt": 999.0},
    )
    outcome = await handle_leased(handler, job)

    assert isinstance(outcome, Success)


async def test_non_numeric_projected_cost_skips_budget_check(tmp_path: Path) -> None:
    """When projected_cost_per_attempt is a non-numeric value (e.g. a string),
    isinstance(projected, int | float) is False and the budget check is skipped."""
    from vibey.domain.engine.services.budget_ledger import BudgetLedger as BudgetLedgerDC

    class FixedBudgetSource:
        def __init__(self, ledger: BudgetLedgerDC) -> None:
            self._ledger = ledger

        async def current(self, project_id: object, cycle: int) -> BudgetLedgerDC:
            return self._ledger

    engine = ScriptedEngine(
        descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP, base_dir=tmp_path / "engine"
    )
    budget = BudgetLedgerDC(turns_spent=0, dollars_spent=9.50, max_turns=None, max_dollars=10.0)
    worktrees = InMemoryWorktrees(tmp_path)
    provisioner = RecordingProvisioner()
    handler = BuildImplementHandler(
        worktrees=worktrees,
        provisioner=provisioner,
        engine=engine,
        ledger=LedgerViews.build(InMemoryLedgerRepository(None)),
        jobs=FakeJobRepository(),
        clock=FixedClock(),
        budget_source=FixedBudgetSource(budget),
    )

    job = _job(
        attempts=2,
        payload={"title": "t", "projected_cost_per_attempt": "not-a-number"},
    )
    outcome = await handle_leased(handler, job)
    assert isinstance(outcome, Success)


def _assert_incomplete(
    outcome: object, failure_class: FailureClass, *, exit_code: int | None = None
) -> None:
    """The detail must name the run, its status and whether any verdict arrived."""
    assert isinstance(outcome, Failure)
    assert outcome.failure_class is failure_class
    tail = "" if exit_code is None else rf" \(exit code {exit_code}\)"
    assert re.fullmatch(
        r"engine run did not report completion "
        r"\(run [0-9a-f-]{36}, status \w+, verdict none\)" + tail,
        outcome.detail,
    ), outcome.detail


async def test_run_without_a_completion_verdict_fails_as_work(tmp_path: Path) -> None:
    now = datetime(2026, 1, 1, tzinfo=UTC).isoformat()
    engine = ScriptedEngine(
        descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP,
        base_dir=tmp_path / "engine",
        script=[{"kind": "SessionSeeded", "at": now, "payload": {"seed_digest": "d1"}}],
    )
    handler, _, _ = _handler(tmp_path, engine=engine, ledger=InMemoryLedgerRepository(None))

    outcome = await handle_leased(handler, _job())

    _assert_incomplete(outcome, FailureClass.WORK)


@pytest.mark.parametrize(("status", "shown"), [("finished", "finished"), (None, "unknown")])
async def test_an_incomplete_run_says_what_status_it_ended_on(
    tmp_path: Path, status: str | None, shown: str
) -> None:
    class _WithStatus(ScriptedEngine):
        def run_status(self, handle: object) -> str | None:
            return status

    now = datetime(2026, 1, 1, tzinfo=UTC).isoformat()
    engine = _WithStatus(
        descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP,
        base_dir=tmp_path / "engine",
        script=[{"kind": "VerdictRendered", "at": now, "payload": {"complete": False}}],
    )
    handler, _, _ = _handler(tmp_path, engine=engine, ledger=InMemoryLedgerRepository(None))

    outcome = await handle_leased(handler, _job())

    assert isinstance(outcome, Failure)
    assert f"status {shown}, verdict says incomplete)" in outcome.detail


@pytest.mark.parametrize(
    ("exit_code", "failure_class"),
    [
        (137, FailureClass.ENGINE),  # SIGKILL, as a shell reports it
        (-9, FailureClass.ENGINE),  # SIGKILL, as asyncio reports it
        (124, FailureClass.ENGINE),  # timeout(1)
        (1, FailureClass.WORK),  # an ordinary non-zero exit is not the engine's fault
        (0, FailureClass.WORK),  # a clean exit without a verdict is the work's
    ],
)
async def test_an_incomplete_run_is_attributed_by_the_engine_from_its_exit_code(
    tmp_path: Path, exit_code: int, failure_class: FailureClass
) -> None:
    """#209: both BUILD handlers hard-coded WORK, so no ENGINE failure could
    ever be produced in production and a dying runner never counted toward
    opening its circuit. The adapter's `attribute` now decides."""
    now = datetime(2026, 1, 1, tzinfo=UTC).isoformat()
    engine = ScriptedEngine(
        descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP,
        base_dir=tmp_path / "engine",
        script=[{"kind": "SessionSeeded", "at": now, "payload": {"seed_digest": "d1"}}],
        exit_code_script=[exit_code],
    )
    handler, _, _ = _handler(tmp_path, engine=engine, ledger=InMemoryLedgerRepository(None))

    outcome = await handle_leased(handler, _job())

    _assert_incomplete(outcome, failure_class, exit_code=exit_code)


# ── wind-down (exit code 75) ─────────────────────────────────────────────────


class _RecordingWindDown:
    """Stands in for WindDownOrchestrator: records the call and returns a
    sentinel Success so the test can prove delegation, not re-test the
    orchestrator's own pipeline."""

    def __init__(self) -> None:
        self.calls: list[dict[str, object]] = []

    async def execute(self, *, job, worktree_path, engine_id, effort, stop):  # type: ignore[no-untyped-def]
        self.calls.append(
            {
                "job_id": job.id,
                "worktree_path": worktree_path,
                "engine_id": engine_id,
                "effort": effort,
                "stop": stop,
            }
        )
        return Success({"wind_down": True})


def _wind_down_script() -> list[dict[str, object]]:
    now = datetime(2026, 1, 1, tzinfo=UTC).isoformat()
    return [{"kind": "SessionSeeded", "at": now, "payload": {"seed_digest": "d1"}}]


async def test_exit_75_with_an_orchestrator_stops_and_delegates(tmp_path: Path) -> None:
    engine = ScriptedEngine(
        descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP,
        base_dir=tmp_path / "engine",
        script=_wind_down_script(),
        exit_code_script=[75],
        stop_remaining=("resume from the snapshot",),
    )
    wind_down = _RecordingWindDown()
    handler = BuildImplementHandler(
        worktrees=InMemoryWorktrees(tmp_path),
        provisioner=RecordingProvisioner(),
        engine=engine,
        ledger=LedgerViews.build(InMemoryLedgerRepository(None)),
        jobs=FakeJobRepository(),
        clock=FixedClock(),
        wind_down=wind_down,  # type: ignore[arg-type]
    )

    outcome = await handle_leased(handler, _job())

    assert outcome == Success({"wind_down": True})
    (call,) = wind_down.calls
    assert call["engine_id"] == ClaudeloopLocalDescriptors.CLAUDELOOP.engine_id
    assert call["worktree_path"] == tmp_path / "item-1"
    stop = call["stop"]
    assert stop.remaining_work == ("resume from the snapshot",)


async def test_exit_75_without_an_orchestrator_keeps_the_old_failure_path(
    tmp_path: Path,
) -> None:
    engine = ScriptedEngine(
        descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP,
        base_dir=tmp_path / "engine",
        script=_wind_down_script(),
        exit_code_script=[75],
    )
    handler, _, _ = _handler(tmp_path, engine=engine, ledger=InMemoryLedgerRepository(None))

    outcome = await handle_leased(handler, _job())

    # Still WORK: without an orchestrator, 75 is an ordinary non-zero exit.
    _assert_incomplete(outcome, FailureClass.WORK, exit_code=75)


async def test_normal_exit_with_an_orchestrator_never_winds_down(tmp_path: Path) -> None:
    engine = ScriptedEngine(
        descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP,
        base_dir=tmp_path / "engine",
        exit_code_script=[0],
    )
    wind_down = _RecordingWindDown()
    handler = BuildImplementHandler(
        worktrees=InMemoryWorktrees(tmp_path),
        provisioner=RecordingProvisioner(),
        engine=engine,
        ledger=LedgerViews.build(InMemoryLedgerRepository(None)),
        jobs=FakeJobRepository(),
        clock=FixedClock(),
        wind_down=wind_down,  # type: ignore[arg-type]
    )

    outcome = await handle_leased(handler, _job(payload={"title": "t"}))

    assert isinstance(outcome, Success)
    assert wind_down.calls == []


async def test_seed_prompt_in_the_payload_reaches_the_engine_verbatim(tmp_path: Path) -> None:
    engine = ScriptedEngine(
        descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP, base_dir=tmp_path / "engine"
    )
    handler, _, _ = _handler(tmp_path, engine=engine, ledger=InMemoryLedgerRepository(None))
    seed = "Objective: resume the relay.\nNext action: close [q-77]."

    outcome = await handle_leased(handler, _job(payload={"title": "ignored", "seed_prompt": seed}))

    assert isinstance(outcome, Success)
    # ScriptedEngine ignores the prompt, so prove it through the renderer.
    from vibey.application.engine.services.build_implement_handler import BuildImplementHandler

    assert BuildImplementHandler._render_prompt("item-1", {"seed_prompt": seed}) == seed
    assert "Implement work item" in BuildImplementHandler._render_prompt(
        "item-1", {"seed_prompt": ""}
    )


class _PromptCapturingEngine(ScriptedEngine):
    prompt = ""

    async def start(self, spec):  # type: ignore[no-untyped-def]
        self.prompt = spec.prompt
        return await super().start(spec)


@pytest.mark.parametrize(("mode", "contains_context"), (("shadow", False), ("inject", True)))
async def test_skills_context_shadow_and_inject_modes(
    tmp_path: Path, mode: str, contains_context: bool
) -> None:
    engine = _PromptCapturingEngine(
        descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP, base_dir=tmp_path / "engine"
    )
    ledger = InMemoryLedgerRepository(None)
    context = ScriptedSkillsContext(_packet(mode))
    handler = BuildImplementHandler(
        worktrees=InMemoryWorktrees(tmp_path),
        provisioner=RecordingProvisioner(),
        engine=engine,
        ledger=LedgerViews.build(ledger),
        jobs=FakeJobRepository(),
        clock=FixedClock(),
        skills_context=context,
    )

    outcome = await handle_leased(handler, _job(payload={"title": "do the thing"}))

    assert isinstance(outcome, Success)
    assert ("Retrieved guidance." in engine.prompt) is contains_context
    artifacts = [event for event in ledger.events if event.kind == "ArtifactProduced"]
    assert len(artifacts) == 1
    assert artifacts[0].payload["mode"] == mode
    assert artifacts[0].payload["skills_release"] == "2.17.0"


async def test_skills_context_never_mutates_a_wind_down_seed(tmp_path: Path) -> None:
    engine = _PromptCapturingEngine(
        descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP, base_dir=tmp_path / "engine"
    )
    context = ScriptedSkillsContext(_packet("inject"))
    handler = BuildImplementHandler(
        worktrees=InMemoryWorktrees(tmp_path),
        provisioner=RecordingProvisioner(),
        engine=engine,
        ledger=LedgerViews.build(InMemoryLedgerRepository(None)),
        jobs=FakeJobRepository(),
        clock=FixedClock(),
        skills_context=context,
    )
    seed = "Objective: resume without losing [q-77]."

    outcome = await handle_leased(handler, _job(payload={"seed_prompt": seed}))

    assert isinstance(outcome, Success)
    assert engine.prompt == seed
    assert context.calls == []


class _FakeRotationSeed:
    def __init__(self, seed: RotationSeed | None) -> None:
        self.seed_to_give = seed
        self.calls: list[tuple[str | None, EngineId]] = []

    async def seed(self, job, *, worktree_path, engine_id):  # type: ignore[no-untyped-def]
        del worktree_path
        self.calls.append((job.assigned_engine, engine_id))
        return self.seed_to_give


def _rotating_handler(tmp_path: Path, engine, rotation, ledger=None):  # type: ignore[no-untyped-def]
    return BuildImplementHandler(
        worktrees=InMemoryWorktrees(tmp_path),
        provisioner=RecordingProvisioner(),
        engine=engine,
        ledger=LedgerViews.build(ledger or InMemoryLedgerRepository(None)),
        jobs=FakeJobRepository(),
        clock=FixedClock(),
        rotation_seed=rotation,
    )


async def test_an_engine_taking_a_job_over_is_handed_the_gated_brief_before_the_item(
    tmp_path: Path,
) -> None:
    engine = _PromptCapturingEngine(
        descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP, base_dir=tmp_path / "engine"
    )
    ledger = InMemoryLedgerRepository(None)
    rotation = _FakeRotationSeed(
        RotationSeed(
            prompt="Objective: resume.\nNext action: close [q-77].",
            previous_engine="codexloop",
            gate_mode="strict",
            gate_attempts=1,
        )
    )
    handler = _rotating_handler(tmp_path, engine, rotation, ledger)

    outcome = await handle_leased(
        handler, _job(assigned_engine="codexloop", payload={"title": "do the thing"})
    )

    assert isinstance(outcome, Success)
    assert rotation.calls == [("codexloop", EngineId.CLAUDELOOP)]
    assert engine.prompt.startswith("Objective: resume.\nNext action: close [q-77].\n\n")
    assert "Implement work item item-1: do the thing" in engine.prompt
    [artifact] = [e for e in ledger.events if e.kind == "ArtifactProduced"]
    assert artifact.payload == {
        "artifact_type": "vibey_rotation_seed",
        "from_engine": "codexloop",
        "to_engine": "claudeloop",
        "gate_mode": "strict",
        "gate_attempts": 1,
    }


async def test_a_takeover_whose_gate_failed_parks_instead_of_running(tmp_path: Path) -> None:
    engine = _PromptCapturingEngine(
        descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP, base_dir=tmp_path / "engine"
    )
    gate = HumanGateRequest(kind="handoff_gate_failed", prompt="how should it proceed?")
    rotation = _FakeRotationSeed(RotationSeed(previous_engine="codexloop", gate=gate))
    handler = _rotating_handler(tmp_path, engine, rotation)

    outcome = await handle_leased(
        handler, _job(assigned_engine="codexloop", payload={"title": "t"})
    )

    assert isinstance(outcome, Park) and outcome.request == gate
    assert engine.prompt == ""


async def test_a_job_that_is_not_a_takeover_runs_on_its_own_prompt(tmp_path: Path) -> None:
    engine = _PromptCapturingEngine(
        descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP, base_dir=tmp_path / "engine"
    )
    rotation = _FakeRotationSeed(None)
    handler = _rotating_handler(tmp_path, engine, rotation)

    outcome = await handle_leased(handler, _job(payload={"title": "do the thing"}))

    assert isinstance(outcome, Success)
    assert rotation.calls == [(None, EngineId.CLAUDELOOP)]
    assert engine.prompt.startswith("Implement work item item-1: do the thing")


async def test_a_wind_down_seed_is_never_seeded_twice(tmp_path: Path) -> None:
    engine = _PromptCapturingEngine(
        descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP, base_dir=tmp_path / "engine"
    )
    rotation = _FakeRotationSeed(RotationSeed(prompt="ANOTHER SEED", previous_engine="codexloop"))
    handler = _rotating_handler(tmp_path, engine, rotation)
    seed = "Objective: resume without losing [q-77]."

    outcome = await handle_leased(
        handler, _job(assigned_engine="codexloop", payload={"seed_prompt": seed})
    )

    assert isinstance(outcome, Success)
    assert engine.prompt == seed
    assert rotation.calls == []


def test_render_prompt_frames_a_repair_without_weakening_checks() -> None:
    from vibey.application.engine.services.build_implement_handler import BuildImplementHandler

    prompt = BuildImplementHandler._render_prompt(
        "item-1",
        {
            "title": "the thing",
            "repair_detail": "gate failed: pytest: FAILED test_x",
            "verification": {"commands": ["pytest -q"]},
        },
    )
    assert "verification is FAILING" in prompt
    assert "FAILED test_x" in prompt
    assert "without weakening the checks" in prompt
    assert "- pytest -q" in prompt

    plain = BuildImplementHandler._render_prompt(
        "item-1", {"title": "the thing", "repair_detail": 123}
    )
    assert "FAILING" not in plain


def test_every_regular_prompt_carries_the_house_rules() -> None:
    """Each rule traces to a live failure: root-level test stubs, pip
    installs into foreign envs, committed generated files. Seed prompts
    (wind-down briefs) stay verbatim and are exempt."""
    from vibey.application.engine.services.build_implement_handler import BuildImplementHandler

    regular = BuildImplementHandler._render_prompt("item-1", {"title": "t"})
    repair = BuildImplementHandler._render_prompt(
        "item-1", {"title": "t", "repair_detail": "gate failed"}
    )
    for prompt in (regular, repair):
        assert "House rules:" in prompt
        assert "tests/" in prompt
        assert "clean checkout" in prompt
        assert "Never commit generated files" in prompt

    seeded = BuildImplementHandler._render_prompt(
        "item-1", {"seed_prompt": "resume from the brief"}
    )
    assert "House rules:" not in seeded


# ── the escalation ladder grant ──────────────────────────────────────────────


async def test_an_answered_gate_extends_the_exhausted_ladder_at_top_effort(
    tmp_path: Path,
) -> None:
    """escalation_exhausted was the last dead-end park: answering
    un-parked the job, attempts were still past the ladder, and it parked
    again forever."""
    from tests.application.fakes import FakeHumanGateRepository
    from vibey.application.engine.models.park import Park
    from vibey.domain.engine.models.effort import Effort as _Effort

    gates = FakeHumanGateRepository()
    captured: dict[str, object] = {}

    class _SpyEngine(ScriptedEngine):
        async def start(self, spec):  # type: ignore[no-untyped-def]
            captured["effort"] = spec.effort
            return await super().start(spec)

    engine = _SpyEngine(
        descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP, base_dir=tmp_path / "engine"
    )
    handler = BuildImplementHandler(
        worktrees=InMemoryWorktrees(tmp_path),
        provisioner=RecordingProvisioner(),
        engine=engine,
        ledger=LedgerViews.build(InMemoryLedgerRepository(None)),
        jobs=FakeJobRepository(),
        clock=FixedClock(),
        human_gates=gates,  # type: ignore[arg-type]
    )
    job = _job(attempts=8, payload={"title": "t"})

    parked = await handle_leased(handler, job)
    assert isinstance(parked, Park)
    assert parked.request.kind == "escalation_exhausted"
    assert '"max_attempts"' in parked.request.prompt

    gate = await gates.raise_gate(job.project_id, job.id, parked.request)
    await gates.answer(gate.gate_id, answer={"max_attempts": 10}, answered_by="operator")
    granted = await handle_leased(handler, job)
    assert isinstance(granted, Success)
    assert captured["effort"] is _Effort.HIGH

    # Past the granted bound it parks again.
    beyond = _job(attempts=11, payload={"title": "t"})
    gate2 = await gates.raise_gate(beyond.project_id, beyond.id, parked.request)
    await gates.answer(gate2.gate_id, answer={"max_attempts": 10}, answered_by="operator")
    reparked = await handle_leased(handler, beyond)
    assert isinstance(reparked, Park)


async def test_exhausted_ladder_without_gates_parks_as_before(tmp_path: Path) -> None:
    from vibey.application.engine.models.park import Park

    engine = ScriptedEngine(
        descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP, base_dir=tmp_path / "engine"
    )
    handler, _, _ = _handler(tmp_path, engine=engine, ledger=InMemoryLedgerRepository(None))

    outcome = await handle_leased(handler, _job(attempts=9))

    assert isinstance(outcome, Park)
    assert outcome.request.kind == "escalation_exhausted"


# ── the cycle budget brake ───────────────────────────────────────────────────


class _FixedBudgetSource:
    def __init__(self, budget) -> None:  # type: ignore[no-untyped-def]
        self._budget = budget

    async def current(self, project_id, cycle):  # type: ignore[no-untyped-def]
        return self._budget


async def test_an_exhausted_cycle_budget_parks_before_any_session(tmp_path: Path) -> None:
    """The runaway brake the repair storms proved missing: no session
    starts once the cycle's recorded spend crosses its cap."""
    from vibey.application.engine.models.park import Park
    from vibey.domain.engine.services.budget_ledger import BudgetLedger

    budget = BudgetLedger(turns_spent=40, dollars_spent=12.5, max_turns=None, max_dollars=10.0)
    engine = ScriptedEngine(
        descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP, base_dir=tmp_path / "engine"
    )
    handler = BuildImplementHandler(
        worktrees=InMemoryWorktrees(tmp_path),
        provisioner=RecordingProvisioner(),
        engine=engine,
        ledger=LedgerViews.build(InMemoryLedgerRepository(None)),
        jobs=FakeJobRepository(),
        clock=FixedClock(),
        budget_source=_FixedBudgetSource(budget),  # type: ignore[arg-type]
    )

    outcome = await handle_leased(handler, _job(payload={"title": "t"}))

    assert isinstance(outcome, Park)
    assert outcome.request.kind == "budget_exhausted"
    assert "$12.50" in outcome.request.prompt
    assert '"max_dollars"' in outcome.request.prompt
    # The grant is for this one job; the prompt says so and names the project-cap command.
    assert "for this job only" in outcome.request.prompt
    assert "`vibey budget set --max-cycle-dollars 22`" in outcome.request.prompt
    assert len(outcome.request.prompt) <= 300  # the digest shows a gate prompt up to 300 chars


async def test_a_budget_grant_raises_the_cap_and_the_session_runs(tmp_path: Path) -> None:
    from tests.application.fakes import FakeHumanGateRepository
    from vibey.application.engine.models.park import Park
    from vibey.domain.engine.services.budget_ledger import BudgetLedger

    budget = BudgetLedger(turns_spent=40, dollars_spent=12.5, max_turns=None, max_dollars=10.0)
    gates = FakeHumanGateRepository()
    engine = ScriptedEngine(
        descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP, base_dir=tmp_path / "engine"
    )
    handler = BuildImplementHandler(
        worktrees=InMemoryWorktrees(tmp_path),
        provisioner=RecordingProvisioner(),
        engine=engine,
        ledger=LedgerViews.build(InMemoryLedgerRepository(None)),
        jobs=FakeJobRepository(),
        clock=FixedClock(),
        budget_source=_FixedBudgetSource(budget),  # type: ignore[arg-type]
        human_gates=gates,  # type: ignore[arg-type]
    )
    job = _job(payload={"title": "t"})

    parked = await handle_leased(handler, job)
    assert isinstance(parked, Park)

    gate = await gates.raise_gate(job.project_id, job.id, parked.request)
    await gates.answer(gate.gate_id, answer={"max_dollars": 30}, answered_by="operator")
    granted = await handle_leased(handler, job)
    assert isinstance(granted, Success)

    # A grant below the spend still parks (turns grant path too). A gate is answered once
    # (compare-and-set), so the second grant answers a second gate, as a real re-park would.
    regate = await gates.raise_gate(job.project_id, job.id, parked.request)
    await gates.answer(
        regate.gate_id, answer={"max_dollars": 11, "max_turns": 30}, answered_by="op"
    )
    still_parked = await handle_leased(handler, job)
    assert isinstance(still_parked, Park)


# ── exit 78: a backend the runner declared misconfigured (ADR-0038) ──────────


async def test_exit_78_parks_for_a_human_instead_of_failing_into_a_retry(tmp_path: Path) -> None:
    """claudeloop exits 78 (EX_CONFIG) for `BackendMisconfigured`: an unreachable
    local server, a model not pulled, a context too small. A WORK failure would retry
    the same fault until the ladder ran out; a park asks the one party who can fix it."""
    from vibey.infrastructure.engine.services.claudeloop_local_descriptors import (
        ClaudeloopLocalDescriptors,
    )

    engine = ScriptedEngine(
        descriptor=ClaudeloopLocalDescriptors.claudeloop_local(),
        base_dir=tmp_path / "engine",
        script=_wind_down_script(),
        exit_code_script=[78],
    )
    jobs = FakeJobRepository()
    handler = BuildImplementHandler(
        worktrees=InMemoryWorktrees(tmp_path),
        provisioner=RecordingProvisioner(),
        engine=engine,
        ledger=LedgerViews.build(InMemoryLedgerRepository(None)),
        jobs=jobs,
        clock=FixedClock(),
    )

    outcome = await handle_leased(handler, _job())

    assert isinstance(outcome, Park)
    assert outcome.request.kind == "engine_misconfigured"
    assert "claudeloop-local" in outcome.request.prompt
    assert "'item-1'" in outcome.request.prompt
    assert "`claudeloop doctor --profile local`" in outcome.request.prompt
    # Nothing downstream was enqueued: the item never ran.
    assert await jobs.claim(_job().project_id, owner="t", lease=timedelta(seconds=5)) is None


async def test_a_completed_run_is_complete_whatever_its_exit_code(tmp_path: Path) -> None:
    """The park is for a run its backend could not serve; a run that reported
    completion was served, and it proceeds to verify."""
    engine = ScriptedEngine(
        descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP,
        base_dir=tmp_path / "engine",
        exit_code_script=[78],
    )
    handler, _, _ = _handler(tmp_path, engine=engine, ledger=InMemoryLedgerRepository(None))

    outcome = await handle_leased(handler, _job(payload={"title": "t"}))

    assert isinstance(outcome, Success)


async def test_a_requeued_defect_runs_the_exhausted_ladder_at_top_effort(tmp_path: Path) -> None:
    """The worker raises a `defect` gate in place of this ladder's grant when the attempts
    all failed alike. Its requeue must run the job: without it the ladder would park again,
    with no new failure to tell it apart, and the job would never run at all."""
    from tests.application.fakes import FakeHumanGateRepository
    from vibey.application.engine.contracts.human_gate_request import HumanGateRequest
    from vibey.application.engine.models.park import Park
    from vibey.domain.engine.models.effort import Effort as _Effort

    gates = FakeHumanGateRepository()
    captured: dict[str, object] = {}

    class _SpyEngine(ScriptedEngine):
        async def start(self, spec):  # type: ignore[no-untyped-def]
            captured["effort"] = spec.effort
            return await super().start(spec)

    handler = BuildImplementHandler(
        worktrees=InMemoryWorktrees(tmp_path),
        provisioner=RecordingProvisioner(),
        engine=_SpyEngine(
            descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP, base_dir=tmp_path / "engine"
        ),
        ledger=LedgerViews.build(InMemoryLedgerRepository(None)),
        jobs=FakeJobRepository(),
        clock=FixedClock(),
        human_gates=gates,  # type: ignore[arg-type]
    )
    job = _job(attempts=8, payload={"title": "t"})
    defect = await gates.raise_gate(
        job.project_id,
        job.id,
        HumanGateRequest(kind="defect", prompt="failed alike", options=("requeue", "abandon")),
    )

    # Unanswered, it grants nothing: the ladder parks as before.
    still_parked = await handle_leased(handler, job)
    assert isinstance(still_parked, Park)
    assert still_parked.request.kind == "escalation_exhausted"

    await gates.answer(defect.gate_id, answer={"choice": "requeue"}, answered_by="operator")
    ran = await handle_leased(handler, job)
    assert isinstance(ran, Success)
    assert captured["effort"] is _Effort.HIGH


class _HangingEngine(ScriptedEngine):
    """Seeds, then never ends its tail -- a wedged session."""

    async def tail(self, handle):  # type: ignore[no-untyped-def]
        import asyncio

        async for event in super().tail(handle):
            yield event
            break
        await asyncio.Event().wait()


async def test_a_session_past_its_wall_clock_limit_fails_as_the_engines(tmp_path: Path) -> None:
    """A hung session kept its job's lease alive forever; now it is stopped and charged
    to the engine, so three in a row open its circuit and the retry rotates away."""
    from datetime import timedelta

    engine = _HangingEngine(
        descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP, base_dir=tmp_path / "engine"
    )
    handler = BuildImplementHandler(
        worktrees=InMemoryWorktrees(tmp_path),
        provisioner=RecordingProvisioner(),
        engine=engine,
        ledger=LedgerViews.build(InMemoryLedgerRepository(None)),
        jobs=FakeJobRepository(),
        clock=FixedClock(),
        run_deadline=timedelta(milliseconds=50),
    )

    outcome = await handle_leased(handler, _job())

    assert isinstance(outcome, Failure)
    assert outcome.failure_class is FailureClass.ENGINE
    assert "claudeloop" in outcome.detail
    assert "wall-clock limit" in outcome.detail


def test_a_node_repository_gets_node_house_rules_and_any_other_the_python_ones(
    tmp_path: Path,
) -> None:
    from vibey.application.engine.services.build_implement_handler import BuildImplementHandler

    (tmp_path / "package.json").write_text("{}")
    node = BuildImplementHandler._house_rules_for(tmp_path)
    (tmp_path / "pyproject.toml").write_text("")
    mixed = BuildImplementHandler._house_rules_for(tmp_path)

    assert "__tests__" in node and "not pytest" in node and "tests/ directory" in node
    assert "Keep every test under tests/" in mixed
    assert "Keep every test under tests/" in BuildImplementHandler._house_rules_for(
        tmp_path / "nothing-here"
    )
    rendered = BuildImplementHandler._render_prompt(
        "ws", {"title": "t", "verification": {"commands": ["npm test"]}}, node
    )
    assert "House rules:\n- Put each test next to the code" in rendered
    assert rendered.endswith("- npm test\n")


# ── a dependent item waits until what it builds on is integrated ─────────────


def _integrate_job(project_id: UUID, work_item_id: str, state: JobState):  # type: ignore[no-untyped-def]
    return replace(
        make_job(project_id, state=state),
        kind="build.integrate",
        work_item_id=work_item_id,
    )


def _dependent(project_id: UUID, depends_on: object):  # type: ignore[no-untyped-def]
    return replace(
        make_job(project_id, attempts=1),
        kind="build.implement",
        work_item_id="c8",
        payload={"title": "t", "verification": {}, "depends_on_items": depends_on},
    )


async def test_a_dependent_waits_until_its_dependency_is_integrated(tmp_path: Path) -> None:
    """c4 started on the bare base because ws's verify and integrate jobs were last in the
    queue; it then searched 55 turns for code that was not there."""
    ledger = InMemoryLedgerRepository(None)
    project = uuid4()
    jobs = FakeJobRepository([_integrate_job(project, "ws", JobState.READY)])
    worktrees = InMemoryWorktrees(tmp_path)
    handler = BuildImplementHandler(
        worktrees=worktrees,
        provisioner=RecordingProvisioner(),
        engine=ScriptedEngine(
            descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP, base_dir=tmp_path / "engine"
        ),
        ledger=LedgerViews.build(ledger),
        jobs=jobs,
        clock=FixedClock(),
    )

    outcome = await handle_leased(handler, _dependent(project, ["ws"]))

    assert isinstance(outcome, Defer)
    assert outcome.capacity is False  # not an engine signal: no circuit may open on it
    assert outcome.retry_at == FixedClock().now() + timedelta(seconds=30)
    assert "waiting for ws to be integrated" in outcome.detail
    assert worktrees.created == [] and not ledger.events  # nothing was started


async def test_a_dependent_runs_once_every_dependency_is_integrated(tmp_path: Path) -> None:
    project = uuid4()
    jobs = FakeJobRepository(
        [
            _integrate_job(project, "ws", JobState.SUCCEEDED),
            _integrate_job(project, "c7", JobState.SUCCEEDED),
        ]
    )
    worktrees = InMemoryWorktrees(tmp_path)
    handler = BuildImplementHandler(
        worktrees=worktrees,
        provisioner=RecordingProvisioner(),
        engine=ScriptedEngine(
            descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP, base_dir=tmp_path / "engine"
        ),
        ledger=LedgerViews.build(InMemoryLedgerRepository(None)),
        jobs=jobs,
        clock=FixedClock(),
    )

    outcome = await handle_leased(handler, _dependent(project, ["ws", "c7"]))

    assert isinstance(outcome, Success)
    assert worktrees.created == [("c8", "HEAD")]


async def test_the_wait_names_only_the_dependencies_still_to_integrate(tmp_path: Path) -> None:
    project = uuid4()
    jobs = FakeJobRepository([_integrate_job(project, "ws", JobState.SUCCEEDED)])
    handler = BuildImplementHandler(
        worktrees=InMemoryWorktrees(tmp_path),
        provisioner=RecordingProvisioner(),
        engine=ScriptedEngine(
            descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP, base_dir=tmp_path / "engine"
        ),
        ledger=LedgerViews.build(InMemoryLedgerRepository(None)),
        jobs=jobs,
        clock=FixedClock(),
    )

    outcome = await handle_leased(handler, _dependent(project, ["ws", "c7"]))

    assert isinstance(outcome, Defer)
    assert outcome.detail.startswith("waiting for c7 to be integrated")


@pytest.mark.parametrize("depends_on", [None, "ws", [], 3])
async def test_a_job_without_a_list_of_dependencies_does_not_wait(
    tmp_path: Path, depends_on: object
) -> None:
    handler = BuildImplementHandler(
        worktrees=InMemoryWorktrees(tmp_path),
        provisioner=RecordingProvisioner(),
        engine=ScriptedEngine(
            descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP, base_dir=tmp_path / "engine"
        ),
        ledger=LedgerViews.build(InMemoryLedgerRepository(None)),
        jobs=FakeJobRepository(),
        clock=FixedClock(),
    )

    outcome = await handle_leased(handler, _dependent(uuid4(), depends_on))

    assert isinstance(outcome, Success)


# ── the prompt carries the brief ─────────────────────────────────────────────


class _PromptRecordingEngine(ScriptedEngine):
    """A scripted engine that keeps the RunSpec it was started with."""

    def __init__(self, *args, **kwargs) -> None:  # type: ignore[no-untyped-def]
        super().__init__(*args, **kwargs)
        self.started: list[object] = []

    async def start(self, spec):  # type: ignore[no-untyped-def]
        self.started.append(spec)
        return await super().start(spec)


class _Specs:
    def __init__(self, spec) -> None:  # type: ignore[no-untyped-def]
        self._spec = spec
        self.loaded: list[tuple[UUID, int]] = []

    async def load(self, project_id: UUID, cycle: int):  # type: ignore[no-untyped-def]
        self.loaded.append((project_id, cycle))
        return self._spec


def _brief_spec():  # type: ignore[no-untyped-def]
    from vibey.domain.engine.models.acceptance_criterion import AcceptanceCriterion
    from vibey.domain.engine.models.constraint import Constraint
    from vibey.domain.engine.models.constraint_kind import ConstraintKind
    from vibey.domain.engine.services.design_spec import DesignSpec

    return DesignSpec(
        objective="Fold the ministry into the site.",
        constraints=(Constraint("Reuse collectionUtils.", ConstraintKind.HARD),),
        non_goals=("Redirects.",),
        criteria=(
            AcceptanceCriterion("C1", "a post", "it builds", "it renders", "a test"),
            AcceptanceCriterion("C2", "a feed", "it builds", "it lists", "a test"),
        ),
        nfrs=(),
        walking_skeleton="one post",
    )


def _brief_payload(**extra: object) -> dict[str, object]:
    return {
        "title": "Walking skeleton",
        "verification": {"commands": ["npm test"]},
        "acceptance_ids": ["C1"],
        "files_touched_hint": ["src/app/ministry/page.tsx"],
        **extra,
    }


async def _prompt_for(tmp_path: Path, payload: dict[str, object], *, specs=None) -> str:  # type: ignore[no-untyped-def]
    engine = _PromptRecordingEngine(
        descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP, base_dir=tmp_path / "engine"
    )
    handler = BuildImplementHandler(
        worktrees=InMemoryWorktrees(tmp_path),
        provisioner=RecordingProvisioner(),
        engine=engine,
        ledger=LedgerViews.build(InMemoryLedgerRepository(None)),
        jobs=FakeJobRepository(),
        clock=FixedClock(),
        specs=specs,
    )
    outcome = await handle_leased(handler, _job(payload=payload))
    assert isinstance(outcome, Success)
    (started,) = engine.started
    return str(started.prompt)  # type: ignore[attr-defined]


async def test_the_engine_is_told_what_is_being_built_and_what_this_item_must_do(
    tmp_path: Path,
) -> None:
    """The whole prompt used to be the item's title, generic rules and the verification
    commands, so a local model spent its sessions searching for what the work was."""
    specs = _Specs(_brief_spec())

    prompt = await _prompt_for(tmp_path, _brief_payload(), specs=specs)

    assert prompt.startswith("Implement work item item-1: Walking skeleton")
    assert "Fold the ministry into the site." in prompt
    assert "[must] Reuse collectionUtils." in prompt
    assert "- C1: given a post, when it builds, then it renders" in prompt and "C2" not in prompt
    assert "- src/app/ministry/page.tsx" in prompt
    assert "Verify your work with:\n- npm test" in prompt  # what it always had
    assert len(specs.loaded) == 1  # the project's spec, for the job's own cycle


async def test_a_repair_keeps_the_brief_and_leads_with_the_failure_to_fix(tmp_path: Path) -> None:
    prompt = await _prompt_for(
        tmp_path,
        _brief_payload(repair_detail="gate failed: npm run build"),
        specs=_Specs(_brief_spec()),
    )

    assert "Fold the ministry into the site." in prompt
    assert prompt.index("# Your task") < prompt.index("This item's verification is FAILING")
    assert "gate failed: npm run build" in prompt


async def test_without_a_spec_reader_the_prompt_is_what_it_always_was(tmp_path: Path) -> None:
    prompt = await _prompt_for(tmp_path, {"title": "do it", "verification": {"commands": ["t"]}})

    assert "# Your task" not in prompt
    assert prompt.startswith("Implement work item item-1: do it\n\nHouse rules:")


async def test_a_project_with_no_accepted_spec_still_gets_the_items_own_brief(
    tmp_path: Path,
) -> None:
    prompt = await _prompt_for(tmp_path, _brief_payload(), specs=_Specs(None))

    assert "## Your work item: Walking skeleton" in prompt
    assert "What is being built" not in prompt


def test_a_wind_down_seed_still_reaches_the_next_engine_verbatim_whatever_the_brief() -> None:
    from vibey.application.engine.services.build_implement_handler import BuildImplementHandler

    assert (
        BuildImplementHandler._render_prompt(
            "i", {"seed_prompt": "the seed"}, brief="# Your task\n"
        )
        == "the seed"
    )


async def test_the_session_asks_for_the_isolation_the_project_configured(tmp_path: Path) -> None:
    from vibey.domain.engine.models.isolation_level import IsolationLevel

    for level in (IsolationLevel.WORKTREE, IsolationLevel.CONTAINER):
        engine = _PromptRecordingEngine(
            descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP, base_dir=tmp_path / f"e-{level}"
        )
        jobs = FakeJobRepository()
        handler = BuildImplementHandler(
            worktrees=InMemoryWorktrees(tmp_path / f"w-{level}"),
            provisioner=RecordingProvisioner(),
            engine=engine,
            ledger=LedgerViews.build(InMemoryLedgerRepository(None)),
            jobs=jobs,
            clock=FixedClock(),
            isolation=level,
        )
        job = _job(payload={"title": "do the thing", "verification": {}})
        jobs.seed_leased(job)
        await handle_leased(handler, job)
        assert [spec.isolation for spec in engine.started] == [level]  # type: ignore[attr-defined]


async def test_a_completed_implement_run_is_measured(tmp_path: Path) -> None:
    engine = ScriptedEngine(
        descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP, base_dir=tmp_path / "engine"
    )
    measurements = InMemoryMeasurements()
    handler = BuildImplementHandler(
        worktrees=InMemoryWorktrees(tmp_path),
        provisioner=RecordingProvisioner(),
        engine=engine,
        ledger=LedgerViews.build(InMemoryLedgerRepository(None)),
        jobs=FakeJobRepository(),
        clock=FixedClock(),
        measurements=measurements,
    )
    job = _job()

    outcome = await handle_leased(handler, job)

    assert isinstance(outcome, Success)
    (run,) = measurements.of(SubjectKind.LOOP)
    assert run.subject.name == engine.descriptor.engine_id.value
    assert run.outcome is MeasuredOutcome.OK
    assert run.scope is not None and run.scope.job_id == job.id


class _Branch:
    """Implements `BuildCheckpointInterface` over a branch with a fixed set of changes."""

    def __init__(self, changed: tuple[str, ...] | None) -> None:
        self._changed = changed
        self.committed: list[str] = []

    async def commit(self, worktree_path: Path, message: str) -> str | None:
        self.committed.append(message)
        return "c0ffee"

    async def changes(self, worktree_path: Path) -> tuple[str, ...] | None:
        return self._changed

    async def diff(self, worktree_path: Path) -> str | None:
        return None


async def _built(
    tmp_path: Path, branch: _Branch, payload: dict[str, object]
) -> tuple[object, FakeJobRepository]:
    jobs = FakeJobRepository()
    handler = BuildImplementHandler(
        worktrees=InMemoryWorktrees(tmp_path),
        provisioner=RecordingProvisioner(),
        engine=ScriptedEngine(
            descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP, base_dir=tmp_path / "engine"
        ),
        ledger=LedgerViews.build(InMemoryLedgerRepository(None)),
        jobs=jobs,
        clock=FixedClock(),
        checkpoint=branch,
    )
    job = _job(payload=payload)
    jobs.seed_leased(job)
    return await handle_leased(handler, job), jobs


async def test_every_run_is_committed_and_one_that_changed_nothing_fails(tmp_path: Path) -> None:
    branch = _Branch(())

    outcome, jobs = await _built(tmp_path, branch, {"verification": {}})

    assert branch.committed == ["chore(vibey): claudeloop run on item-1"]
    assert isinstance(outcome, Failure) and outcome.failure_class is FailureClass.WORK
    assert "no change against its base" in outcome.detail


@pytest.mark.parametrize("changed", [("src/a.py",), None])
async def test_a_run_that_did_not_write_a_file_its_check_names_fails(
    tmp_path: Path, changed: tuple[str, ...] | None
) -> None:
    payload: dict[str, object] = {
        "verification": {"commands": ["pytest -q tests/test_ws.py", "cat dist/out.txt"]},
        "files_touched_hint": ["tests/"],
    }

    outcome, _ = await _built(tmp_path, _Branch(changed), payload)

    assert isinstance(outcome, Failure)
    assert outcome.detail.endswith("verification names: tests/test_ws.py")


@pytest.mark.parametrize(
    "payload",
    [
        {"verification": {"commands": ["pytest -q"]}, "files_touched_hint": ["src/"]},
        {"verification": {"commands": "pytest"}},
        {"files_touched_hint": "src/"},
    ],
)
async def test_a_run_whose_named_files_are_not_missing_succeeds(
    tmp_path: Path, payload: dict[str, object]
) -> None:
    outcome, _ = await _built(tmp_path, _Branch(("src/a.py",)), payload)

    assert isinstance(outcome, Success)


@pytest.mark.parametrize(
    ("attempts", "failure_class", "told"),
    [(2, "work", True), (2, "engine", True), (2, "capacity", False), (1, "work", False)],
)
async def test_a_retried_item_is_told_why_it_came_back(
    tmp_path: Path, attempts: int, failure_class: str, told: bool
) -> None:
    engine = _PromptCapturingEngine(
        descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP, base_dir=tmp_path / "engine"
    )
    jobs = FakeJobRepository()
    handler = BuildImplementHandler(
        worktrees=InMemoryWorktrees(tmp_path),
        provisioner=RecordingProvisioner(),
        engine=engine,
        ledger=LedgerViews.build(InMemoryLedgerRepository(None)),
        jobs=jobs,
        clock=FixedClock(),
    )
    job = _job(
        attempts=attempts,
        payload={"title": "t", "verification": {}},
        last_error={"class": failure_class, "detail": "the diff review did not approve"},
    )
    jobs.seed_leased(job)

    await handle_leased(handler, job)

    assert ("Why this item came back" in engine.prompt) is told
    assert ("the diff review did not approve" in engine.prompt) is told
