# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A gate command that never started is the operator's to fix: every phase that runs one
parks for them and buys no repair session."""

from collections.abc import Sequence
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import uuid4

import pytest

from tests.application.fakes import FakeJobRepository, handle_leased
from tests.fakes.build import (
    InMemoryIntegrationBranch,
    InMemoryWorktrees,
    RecordingProvisioner,
    ScriptedGatePrograms,
    ScriptedGateRunner,
)
from tests.fakes.design import InMemoryDesignSpecRepository
from tests.fakes.ledger import LedgerViews
from tests.fakes.ledger_repository import InMemoryLedgerRepository
from tests.fakes.projects import InMemoryProjectRepository
from tests.fakes.review import InMemoryReviewArtifactWriter
from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.contracts.project_record import ProjectRecord
from vibey.application.engine.models.defer import Defer
from vibey.application.engine.models.gate_result import GateResult
from vibey.application.engine.models.merge_outcome import MergeOutcome
from vibey.application.engine.models.park import Park
from vibey.application.engine.models.success import Success
from vibey.application.engine.models.unstarted_command import UnstartedCommand
from vibey.application.engine.models.verify_repair_policy import VerifyRepairPolicy
from vibey.application.engine.services.build_implement_handler import BuildImplementHandler
from vibey.application.engine.services.build_integrate_handler import BuildIntegrateHandler
from vibey.application.engine.services.build_verify_handler import BuildVerifyHandler
from vibey.application.engine.services.gate_preflight import GatePreflight
from vibey.application.engine.services.review_demo_handler import ReviewDemoHandler
from vibey.application.engine.services.unstartable_gate import UnstartableGate
from vibey.domain.engine.models.acceptance_criterion import AcceptanceCriterion
from vibey.domain.engine.models.effort import Effort
from vibey.domain.engine.models.job_state import JobState
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.services.defect import Defect
from vibey.domain.engine.services.design_spec import DesignSpec
from vibey.domain.engine.services.gate_program import GateProgram
from vibey.domain.engine.services.job import Job
from vibey.infrastructure.engine.services.claudeloop_local_descriptors import (
    ClaudeloopLocalDescriptors,
)
from vibey.infrastructure.engine.services.scripted_engine import ScriptedEngine
from vibey.infrastructure.engine.services.subprocess_automated_review_runner import (
    SubprocessAutomatedReviewRunner,
)

NOW = datetime(2026, 12, 30, tzinfo=UTC)
PROJECT = uuid4()
KIND = "gate_command_unstartable"
COMMAND = "pytest backend/tests/test_report.py -v"
ARGV = ("pytest", "backend/tests/test_report.py", "-v")


class _Clock:
    def now(self) -> datetime:
        return NOW


def _unstarted(program: str = "pytest") -> GateResult:
    return GateResult(
        127,
        "",
        f"gate command could not start: No such file or directory: '{program}'",
        started=False,
        program=program,
    )


def _job(
    kind: str, *, item: str = "ws", commands: Sequence[str] = (COMMAND,), attempts: int = 1
) -> JobRecord:
    return JobRecord(
        id=uuid4(),
        project_id=PROJECT,
        cycle=1,
        phase=Phase.BUILD,
        kind=kind,
        state=JobState.READY,
        priority=0,
        work_item_id=item,
        payload={
            "title": "report",
            "verification": {"commands": list(commands), "criteria_checked": ["AC-1"]},
        },
        requirement={"effort": Effort.STANDARD.name.lower()},
        idempotency_key=f"key-{uuid4()}",
        attempts=attempts,
        max_attempts=7,
        run_after=NOW,
        lease_owner=None,
        lease_expires_at=None,
        assigned_engine=None,
        last_error=None,
        created_at=NOW,
        updated_at=NOW,
    )


class _Reader:
    async def all_for_project(self, project_id: object) -> tuple[()]:
        return ()


def _verify(
    tmp_path: Path,
    gates: ScriptedGateRunner,
    jobs: FakeJobRepository,
    ledger: InMemoryLedgerRepository,
    **extra: Any,
) -> BuildVerifyHandler:
    return BuildVerifyHandler(
        worktrees=InMemoryWorktrees(tmp_path),
        gates=gates,
        reviewer=ScriptedEngine(
            descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP, base_dir=tmp_path / "r"
        ),
        ledger=LedgerViews.build(ledger),
        jobs=jobs,
        clock=_Clock(),
        repair=VerifyRepairPolicy(ledger_reader=_Reader(), clock=_Clock(), backoff=timedelta(1)),
        **extra,
    )


def _integrate(
    tmp_path: Path,
    gates: ScriptedGateRunner,
    jobs: FakeJobRepository,
    ledger: InMemoryLedgerRepository,
    **extra: Any,
) -> BuildIntegrateHandler:
    return BuildIntegrateHandler(
        integration=InMemoryIntegrationBranch(tmp_path, default=MergeOutcome(ok=True, detail="")),
        gates=gates,
        ledger=LedgerViews.build(ledger),
        jobs=jobs,
        clock=_Clock(),
        ledger_reader=_Reader(),
        **extra,
    )


async def _repairs(jobs: FakeJobRepository) -> tuple[JobRecord, ...]:
    return await jobs.list_for_cycle(PROJECT, cycle=1, kind="build.implement")


def _assert_parked_for_the_operator(outcome: object, *, item: str, directory: Path) -> None:
    assert isinstance(outcome, Park), outcome
    assert outcome.request.kind == KIND
    assert outcome.request.options == Defect.DEFECT_OPTIONS
    for part in (item, COMMAND, "'pytest'", str(directory), "PATH", "requeue", "abandon"):
        assert part in outcome.request.prompt, part


async def test_verify_parks_and_buys_no_repair_when_the_program_is_missing(tmp_path: Path) -> None:
    jobs, ledger = FakeJobRepository(), InMemoryLedgerRepository(None)
    handler = _verify(tmp_path, ScriptedGateRunner(default=_unstarted()), jobs, ledger)

    outcome = await handle_leased(handler, _job("build.verify"))

    _assert_parked_for_the_operator(outcome, item="ws", directory=tmp_path / "ws")
    assert await _repairs(jobs) == ()
    assert ledger.events == ()  # no finding, no trajectory: nothing was measured


async def test_verify_still_repairs_a_gate_that_ran_and_failed(tmp_path: Path) -> None:
    jobs, ledger = FakeJobRepository(), InMemoryLedgerRepository(None)
    handler = _verify(
        tmp_path, ScriptedGateRunner(default=GateResult(127, "", "sh: x: not found")), jobs, ledger
    )
    job = _job("build.verify")
    jobs.seed_leased(job)

    outcome = await handle_leased(handler, job)

    assert isinstance(outcome, Defer), outcome
    assert len(await _repairs(jobs)) == 1


async def test_verify_repairs_a_script_the_work_itself_was_to_make(tmp_path: Path) -> None:
    jobs, ledger = FakeJobRepository(), InMemoryLedgerRepository(None)
    gates = ScriptedGateRunner(default=_unstarted("./scripts/check.sh"))
    handler = _verify(tmp_path, gates, jobs, ledger)
    job = _job("build.verify", commands=("./scripts/check.sh",))
    jobs.seed_leased(job)

    outcome = await handle_leased(handler, job)

    assert isinstance(outcome, Defer), outcome
    assert len(await _repairs(jobs)) == 1


async def test_integrate_parks_and_buys_no_repair_when_the_program_is_missing(
    tmp_path: Path,
) -> None:
    jobs, ledger = FakeJobRepository(), InMemoryLedgerRepository(None)
    handler = _integrate(tmp_path, ScriptedGateRunner(default=_unstarted()), jobs, ledger)

    outcome = await handle_leased(handler, _job("build.integrate"))

    assert isinstance(outcome, Park), outcome
    assert outcome.request.kind == KIND
    assert "'pytest'" in outcome.request.prompt
    assert await _repairs(jobs) == ()
    assert ledger.events == ()


async def test_integrate_still_repairs_a_gate_that_ran_and_failed(tmp_path: Path) -> None:
    jobs, ledger = FakeJobRepository(), InMemoryLedgerRepository(None)
    handler = _integrate(
        tmp_path, ScriptedGateRunner(default=GateResult(1, "", "1 failed")), jobs, ledger
    )
    job = _job("build.integrate")
    jobs.seed_leased(job)

    outcome = await handle_leased(handler, job)

    assert isinstance(outcome, Defer), outcome
    assert len(await _repairs(jobs)) == 1


def _implement(
    tmp_path: Path,
    jobs: FakeJobRepository,
    programs: ScriptedGatePrograms,
    ledger: InMemoryLedgerRepository,
    **extra: Any,
) -> tuple[BuildImplementHandler, InMemoryWorktrees]:
    worktrees = InMemoryWorktrees(tmp_path)
    handler = BuildImplementHandler(
        worktrees=worktrees,
        provisioner=RecordingProvisioner(),
        engine=ScriptedEngine(
            descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP, base_dir=tmp_path / "engine"
        ),
        ledger=LedgerViews.build(ledger),
        jobs=jobs,
        clock=_Clock(),
        preflight=GatePreflight(programs=programs, jobs=jobs, checkout=tmp_path),
        **extra,
    )
    return handler, worktrees


async def test_the_preflight_parks_before_any_engine_work_and_lists_every_item(
    tmp_path: Path,
) -> None:
    jobs, ledger = FakeJobRepository(), InMemoryLedgerRepository(None)
    skeleton = _job("build.implement")
    jobs.seed_leased(skeleton)
    jobs.seed_leased(_job("build.implement", item="item-2", commands=("ruff check .", "pytest -q")))
    jobs.seed_leased(_job("build.implement", item="item-3", commands=("ruff check .",)))
    handler, worktrees = _implement(tmp_path, jobs, ScriptedGatePrograms("pytest"), ledger)

    outcome = await handle_leased(handler, skeleton)

    assert isinstance(outcome, Park), outcome
    assert outcome.request.kind == KIND
    assert "ws" in outcome.request.prompt and "item-2" in outcome.request.prompt
    assert "pytest -q" in outcome.request.prompt
    assert "item-3" not in outcome.request.prompt
    assert worktrees.created == []  # nothing was built, so nothing was spent
    assert ledger.events == ()


async def test_the_preflight_never_asks_about_a_path_inside_the_checkout(tmp_path: Path) -> None:
    jobs = FakeJobRepository()
    job = _job(
        "build.implement",
        commands=("./scripts/check.sh", "backend/bin/run", f"{tmp_path}/tool", "/opt/tool", "true"),
    )
    jobs.seed_leased(job)
    programs = ScriptedGatePrograms()

    assert await GatePreflight(programs=programs, jobs=jobs, checkout=tmp_path).check(job) is None
    assert programs.asked == [("/opt/tool", "true")]


async def test_a_requeue_after_the_fix_goes_through(tmp_path: Path) -> None:
    jobs, ledger = FakeJobRepository(), InMemoryLedgerRepository(None)
    job = _job("build.implement")
    jobs.seed_leased(job)
    programs = ScriptedGatePrograms("pytest")
    handler, worktrees = _implement(tmp_path, jobs, programs, ledger)
    assert isinstance(await handle_leased(handler, job), Park)

    programs.missing.clear()  # the operator installs it
    outcome = await handle_leased(handler, job)

    assert isinstance(outcome, Success), outcome
    assert worktrees.created


async def test_review_parks_rather_than_reporting_a_finding_about_the_code(tmp_path: Path) -> None:
    projects = InMemoryProjectRepository(
        stored=[ProjectRecord(PROJECT, "p", tmp_path, Phase.REVIEW, 1, 3, {}, NOW, NOW)]
    )
    reviewer = SubprocessAutomatedReviewRunner(
        projects=projects,
        gates=ScriptedGateRunner(default=_unstarted("bandit")),
        security_commands=(("bandit", "-r", "."),),
        code_review_commands=(("bandit", "--version"),),
    )
    ledger = InMemoryLedgerRepository(None)
    specs = InMemoryDesignSpecRepository()
    specs.specs[(PROJECT, 1)] = DesignSpec(
        objective="Deliver a report",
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
    handler = ReviewDemoHandler(
        specs=specs,
        ledger=LedgerViews.review(ledger),
        artifacts=InMemoryReviewArtifactWriter(projects),
        jobs=FakeJobRepository(),
        clock=_Clock(),
        automated_reviewer=reviewer,
    )

    outcome = await handler.handle(_job("review.demo"))

    assert isinstance(outcome, Park), outcome
    assert outcome.request.kind == KIND
    assert "bandit -r ." in outcome.request.prompt
    assert "bandit --version" in outcome.request.prompt
    assert ledger.events == ()  # no finding, and no earlier finding superseded


async def test_a_requeue_is_offered_and_an_abandon_cancels(tmp_path: Path) -> None:
    policy = Defect.defect_answers()

    assert policy.abandons(KIND, {"choice": "abandon"})
    assert not policy.abandons(KIND, {"choice": "requeue"})
    assert KIND in Job.QUEUE_GATE_KINDS  # answering it grants a handler nothing


@pytest.mark.parametrize(
    ("program", "the_works"),
    [
        ("./scripts/check.sh", True),
        ("scripts/check.sh", True),
        ("/repo/bin/check", True),
        ("pytest", False),
        ("/usr/bin/pytest", False),
        ("../outside.sh", False),
        (".venv/bin/pytest", False),
        ("web/node_modules/.bin/jest", False),
    ],
)
def test_only_a_program_the_work_was_to_make_is_the_works_fault(
    program: str, the_works: bool
) -> None:
    assert GateProgram.made_by_the_work(program, "/repo") is the_works


@pytest.mark.parametrize(
    "verification",
    [{}, {"commands": "pytest"}, {"commands": ["", "pytest 'unclosed"]}],
    ids=["none", "not a list", "unreadable or empty"],
)
async def test_the_preflight_leaves_what_it_cannot_read_to_the_gate(
    tmp_path: Path, verification: dict[str, object]
) -> None:
    jobs = FakeJobRepository()
    job = replace(_job("build.implement"), payload={"verification": verification})
    jobs.seed_leased(job)
    programs = ScriptedGatePrograms("pytest")

    assert await GatePreflight(programs=programs, jobs=jobs, checkout=tmp_path).check(job) is None
    assert programs.asked == []


def test_a_missing_directory_asks_for_the_directory_not_a_program() -> None:
    request = UnstartableGate().request(
        (
            UnstartedCommand(
                subject="work item 'a'",
                command="pytest",
                program="",
                directory="/w/a",
                reason="gate command could not start: /w/a is not a directory",
            ),
        )
    )

    assert "could not start in /w/a" in request.prompt
    assert "Restore the directory" in request.prompt
    assert "Install the program" not in request.prompt
