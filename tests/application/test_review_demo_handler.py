# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
import json
from collections.abc import Mapping
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

import pytest

from tests.application.fakes import FakeJobRepository
from tests.fakes.design import InMemoryDesignSpecRepository
from tests.fakes.ledger import LedgerViews
from tests.fakes.ledger_repository import InMemoryLedgerRepository
from tests.fakes.projects import InMemoryProjectRepository
from tests.fakes.review import InMemoryReviewArtifactWriter, ScriptedAutomatedReviewRunner
from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.contracts.project_record import ProjectRecord
from vibey.application.engine.models.automated_finding import AutomatedFinding
from vibey.application.engine.models.failure import Failure
from vibey.application.engine.models.success import Success
from vibey.application.engine.services.interfaces.clock_interface import ClockInterface
from vibey.application.engine.services.review_demo_handler import ReviewDemoHandler
from vibey.domain.engine.models.acceptance_criterion import AcceptanceCriterion
from vibey.domain.engine.models.ambiguity import Ambiguity
from vibey.domain.engine.models.declared_runner import DeclaredRunner
from vibey.domain.engine.models.effort import Effort
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.failure_class import FailureClass
from vibey.domain.engine.models.gate_run import GateRun
from vibey.domain.engine.models.item_evidence import ItemEvidence
from vibey.domain.engine.models.job_state import JobState
from vibey.domain.engine.models.ledger_event import LedgerEvent
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.provenance import Provenance
from vibey.domain.engine.models.severity import Severity
from vibey.domain.engine.services.design_spec import DesignSpec
from vibey.domain.engine.services.projections import Projections
from vibey.domain.engine.services.worktree_naming import WorktreeNaming

NOW = datetime(2026, 8, 15, tzinfo=UTC)


class FixedClock(ClockInterface):
    def now(self) -> datetime:
        return NOW


PROJECT = uuid4()


@pytest.fixture
def artifacts(tmp_path: Path) -> InMemoryReviewArtifactWriter:
    project = ProjectRecord(PROJECT, "p", tmp_path, Phase.REVIEW, 1, 3, {}, NOW, NOW)
    return InMemoryReviewArtifactWriter(InMemoryProjectRepository(stored=[project]))


def _specs(spec: DesignSpec | None = None) -> InMemoryDesignSpecRepository:
    specs = InMemoryDesignSpecRepository()
    if spec is not None:
        specs.specs[(PROJECT, 1)] = spec
    return specs


def _appended(
    ledger: InMemoryLedgerRepository, *, since: int = 0
) -> list[tuple[EventKind, Mapping[str, object]]]:
    """What the handler wrote, past the `since` events the test seeded."""
    return [(event.kind, event.payload) for event in ledger.events[since:]]


def _make_job(
    *,
    kind: str = "review.demo",
    phase: Phase = Phase.REVIEW,
    work_item_id: str | None = None,
    payload: dict[str, object] | None = None,
) -> JobRecord:
    now = NOW
    return JobRecord(
        id=uuid4(),
        project_id=PROJECT,
        cycle=1,
        phase=phase,
        kind=kind,
        state=JobState.READY,
        priority=0,
        work_item_id=work_item_id,
        payload=payload or {},
        requirement={"effort": Effort.HIGH.name.lower()},
        idempotency_key=f"key-{uuid4()}",
        attempts=0,
        max_attempts=7,
        run_after=now,
        lease_owner=None,
        lease_expires_at=None,
        assigned_engine=None,
        last_error=None,
        created_at=now,
        updated_at=now,
    )


async def test_review_demo_handler_rejects_wrong_kind(
    artifacts: InMemoryReviewArtifactWriter,
) -> None:
    handler = ReviewDemoHandler(
        specs=_specs(),
        ledger=LedgerViews.review(InMemoryLedgerRepository(None)),
        artifacts=artifacts,
        jobs=FakeJobRepository(),
        clock=FixedClock(),
    )
    outcome = await handler.handle(_make_job(kind="build.verify"))
    assert isinstance(outcome, Failure)
    assert outcome.failure_class == FailureClass.VIBEY


async def test_review_demo_handler_fails_when_spec_missing(
    artifacts: InMemoryReviewArtifactWriter,
) -> None:
    handler = ReviewDemoHandler(
        specs=_specs(None),
        ledger=LedgerViews.review(InMemoryLedgerRepository(None)),
        artifacts=artifacts,
        jobs=FakeJobRepository(),
        clock=FixedClock(),
    )
    outcome = await handler.handle(_make_job())
    assert isinstance(outcome, Failure)
    assert outcome.failure_class == FailureClass.WORK
    assert "no accepted design spec" in outcome.detail


async def test_review_demo_handler_generates_all_artifacts_and_enqueues_collect(
    artifacts: InMemoryReviewArtifactWriter,
) -> None:
    spec = DesignSpec(
        objective="Deliver notes app",
        constraints=(),
        non_goals=(),
        criteria=(
            AcceptanceCriterion(
                criterion_id="AC-1",
                given="a blank notebook",
                when="create note is clicked",
                then="a new note is opened",
                fit="created within 100ms",
            ),
        ),
        nfrs=(),
        walking_skeleton="walking skeleton",
    )
    events = (
        LedgerEvent(
            event_id=uuid4(),
            project_id=PROJECT,
            cycle=1,
            phase=Phase.DESIGN,
            seq=1,
            kind=EventKind.ASSUMPTION_STATED,
            engine_id=EngineId.CLAUDELOOP,
            job_id=uuid4(),
            causation_id=None,
            correlation_id=uuid4(),
            provenance=Provenance.TRUSTED,
            produced_at=NOW,
            payload={"assumption_id": "a-1", "text": "Local sqlite storage"},
            digest="abc",
        ),
    )
    specs = _specs(spec)
    job = _make_job()
    seeded = (*events, _gate_results_event(job, "wi-1", ("pytest tests/", 0, "3 passed")))
    ledger = InMemoryLedgerRepository(None, stored=seeded)
    jobs = FakeJobRepository()

    handler = ReviewDemoHandler(
        specs=specs,
        ledger=LedgerViews.review(ledger),
        artifacts=artifacts,
        jobs=jobs,
        clock=FixedClock(),
    )

    outcome = await handler.handle(job)

    assert isinstance(outcome, Success)
    assert "DEMO.md" in artifacts.files
    assert "run-it.sh" in artifacts.files
    assert "walkthrough.md" in artifacts.files
    assert "deltas.md" in artifacts.files
    assert "evidence/test-report.xml" in artifacts.files
    assert "evidence/coverage.json" in artifacts.files

    # Deltas contains the assumption from ledger
    assert "a-1" in artifacts.files["deltas.md"]
    assert "Local sqlite storage" in artifacts.files["deltas.md"]

    # run-it.sh marked executable
    assert "run-it.sh" in artifacts.executables

    # ARTIFACT_PRODUCED ledger event recorded
    assert any(
        kind == EventKind.ARTIFACT_PRODUCED for kind, _ in _appended(ledger, since=len(seeded))
    )

    # review.collect job enqueued
    enqueued = list(jobs._jobs.values())
    collect_job = next((j for j in enqueued if j.kind == "review.collect"), None)
    assert collect_job is not None
    assert collect_job.phase == Phase.REVIEW
    assert collect_job.requirement.get("effort") == "high"


def _finding_ledger_event(
    kind: EventKind, finding_id: str, *, automated: bool = True
) -> LedgerEvent:
    payload: dict[str, object] = {"finding_id": finding_id}
    if kind is EventKind.FINDING_RAISED and automated:
        payload["automated"] = True
    return LedgerEvent(
        event_id=uuid4(),
        project_id=PROJECT,
        cycle=1,
        phase=Phase.REVIEW,
        seq=1,
        kind=kind,
        engine_id=None,
        job_id=uuid4(),
        causation_id=None,
        correlation_id=uuid4(),
        provenance=Provenance.TRUSTED,
        produced_at=NOW,
        payload=payload,
        digest="abc",
    )


async def test_fresh_scan_supersedes_stale_automated_findings(
    artifacts: InMemoryReviewArtifactWriter,
) -> None:
    """A stale worktree's dead-code finding looped an accepted review
    back into BUILD live: anything still true is re-raised by the fresh
    scan, so everything older is superseded. User findings are never
    touched."""
    spec = DesignSpec(
        objective="x",
        constraints=(),
        non_goals=(),
        criteria=(),
        nfrs=(),
        walking_skeleton="ws",
    )
    events = (
        _finding_ledger_event(EventKind.FINDING_RAISED, "f_code_1_stale111"),
        _finding_ledger_event(EventKind.FINDING_RAISED, "f_code_1_fixed222"),
        _finding_ledger_event(EventKind.FINDING_RESOLVED, "f_code_1_fixed222"),
        _finding_ledger_event(EventKind.FINDING_RAISED, "f_user_1_human333", automated=False),
    )
    ledger = InMemoryLedgerRepository(None, stored=events)
    handler = ReviewDemoHandler(
        specs=_specs(spec),
        ledger=LedgerViews.review(ledger),
        artifacts=artifacts,
        jobs=FakeJobRepository(),
        clock=FixedClock(),
        automated_reviewer=ScriptedAutomatedReviewRunner(),
    )

    outcome = await handler.handle(_make_job())

    assert isinstance(outcome, Success)
    resolutions = [
        payload
        for kind, payload in _appended(ledger, since=len(events))
        if kind is EventKind.FINDING_RESOLVED
    ]
    assert [p["finding_id"] for p in resolutions] == ["f_code_1_stale111"]
    assert "superseded" in str(resolutions[0]["resolution"])


def _demo_handler(
    ledger: InMemoryLedgerRepository,
    artifacts: InMemoryReviewArtifactWriter,
    reviewer: ScriptedAutomatedReviewRunner,
) -> ReviewDemoHandler:
    spec = DesignSpec(
        objective="x",
        constraints=(),
        non_goals=(),
        criteria=(),
        nfrs=(),
        walking_skeleton="ws",
    )
    return ReviewDemoHandler(
        specs=_specs(spec),
        ledger=LedgerViews.review(ledger),
        artifacts=artifacts,
        jobs=FakeJobRepository(),
        clock=FixedClock(),
        automated_reviewer=reviewer,
    )


SECRET = AutomatedFinding(category="security", text="a secret in the diff", severity=Severity.HIGH)


async def test_a_refound_finding_stays_open_under_its_own_id(
    artifacts: InMemoryReviewArtifactWriter,
) -> None:
    """#1889: a second scan that finds the same thing must not leave a RESOLVED twin. Two
    identical findings in one scan are one finding."""
    ledger = InMemoryLedgerRepository(None)
    reviewer = ScriptedAutomatedReviewRunner(default=(SECRET, SECRET))
    handler = _demo_handler(ledger, artifacts, reviewer)
    job = _make_job()

    await handler.handle(job)
    await handler.handle(job)

    findings = Projections.build_deltas(ledger.events).findings
    assert [(f.text, f.resolved) for f in findings] == [("a secret in the diff", False)]
    kinds = [event.kind for event in ledger.events]
    assert kinds.count(EventKind.FINDING_RAISED) == 1
    assert EventKind.FINDING_RESOLVED not in kinds


@pytest.mark.parametrize("supplied", [None, "f_runner_named"])
async def test_a_finding_found_again_after_it_was_resolved_is_open(
    artifacts: InMemoryReviewArtifactWriter, supplied: str | None
) -> None:
    """A resolved id stays resolved in the projection, so a recurrence takes a new one."""
    ledger = InMemoryLedgerRepository(None)
    found = (replace(SECRET, finding_id=supplied),)
    job = _make_job()

    for scan in (found, (), found, (), found, found):
        reviewer = ScriptedAutomatedReviewRunner(default=scan)
        await _demo_handler(ledger, artifacts, reviewer).handle(job)

    findings = Projections.build_deltas(ledger.events).findings
    assert [f.resolved for f in findings] == [True, True, False]
    ids = [f.finding_id for f in findings]
    assert ids[1:] == [f"{ids[0]}_2", f"{ids[0]}_3"]
    assert supplied is None or ids[0] == supplied


def _gate_results_event(
    job: JobRecord, work_item_id: str, *runs: tuple[str, int, str], cycle: int | None = None
) -> LedgerEvent:
    """What a successful build.integrate records for one work item."""
    item = ItemEvidence(
        work_item_id=work_item_id,
        runs=tuple(GateRun(command, code, tail) for command, code, tail in runs),
    )
    payload = item.to_payload(cycle=job.cycle if cycle is None else cycle)
    return LedgerEvent(
        event_id=uuid4(),
        project_id=job.project_id,
        cycle=job.cycle if cycle is None else cycle,
        phase=Phase.BUILD,
        seq=1,
        kind=EventKind.ARTIFACT_PRODUCED,
        engine_id=None,
        job_id=uuid4(),
        causation_id=None,
        correlation_id=uuid4(),
        provenance=Provenance.TRUSTED,
        produced_at=NOW,
        payload=payload,
        digest="abc",
    )


def _notes_spec() -> DesignSpec:
    return DesignSpec(
        objective="Deliver notes app",
        constraints=(),
        non_goals=(),
        criteria=(
            AcceptanceCriterion(
                criterion_id="AC-1",
                given="a blank notebook",
                when="create note is clicked",
                then="a new note is opened",
                fit="created within 100ms",
            ),
        ),
        nfrs=(),
        walking_skeleton="walking skeleton",
    )


async def test_the_reviewer_sees_exactly_what_the_integration_gates_did(
    artifacts: InMemoryReviewArtifactWriter,
) -> None:
    """review.demo was enqueued with no payload and showed a hard-coded
    "0 failures" report and 100% green coverage on every REVIEW."""
    job = _make_job()
    ledger = InMemoryLedgerRepository(
        None,
        stored=(
            _gate_results_event(job, "wi-1", ("pytest tests/", 0, "3 passed")),
            _gate_results_event(job, "wi-2", ("ruff check .", 0, "(no output)")),
            # Another cycle's record never counts.
            _gate_results_event(job, "wi-9", ("make", 0, ""), cycle=job.cycle + 1),
        ),
    )
    handler = ReviewDemoHandler(
        specs=_specs(_notes_spec()),
        ledger=LedgerViews.review(ledger),
        artifacts=artifacts,
        jobs=FakeJobRepository(),
        clock=FixedClock(),
    )

    outcome = await handler.handle(job)

    assert isinstance(outcome, Success)
    assert outcome.result["evidence_measured"] is True
    report = artifacts.files["evidence/test-report.xml"]
    assert 'name="pytest tests/"' in report
    assert 'name="ruff check ."' in report
    assert "wi-9" not in report
    assert 'tests="2" failures="0" skipped="0"' in report
    coverage = json.loads(artifacts.files["evidence/coverage.json"])
    assert coverage["measured"] is False
    assert (
        "2 integration gate run(s) across 2 work item(s); 0 failed." in (artifacts.files["DEMO.md"])
    )


async def test_a_payload_can_no_longer_supply_its_own_evidence(
    artifacts: InMemoryReviewArtifactWriter,
) -> None:
    """Evidence comes from the ledger only: a job payload is not a measurement."""
    job = _make_job(payload={"test_report": "<xml>passed</xml>", "coverage": '{"coverage": 100}'})
    ledger = InMemoryLedgerRepository(
        None, stored=(_gate_results_event(job, "wi-1", ("pytest", 0, "ok")),)
    )
    handler = ReviewDemoHandler(
        specs=_specs(_notes_spec()),
        ledger=LedgerViews.review(ledger),
        artifacts=artifacts,
        jobs=FakeJobRepository(),
        clock=FixedClock(),
    )

    await handler.handle(job)

    assert "<xml>passed</xml>" not in artifacts.files["evidence/test-report.xml"]
    assert '"coverage": 100' not in artifacts.files["evidence/coverage.json"]


async def test_a_cycle_with_no_record_reaches_the_reviewer_marked_unmeasured(
    artifacts: InMemoryReviewArtifactWriter,
) -> None:
    """No integrate record is not a pass: every artifact says nothing was measured."""
    job = _make_job()
    handler = ReviewDemoHandler(
        specs=_specs(_notes_spec()),
        ledger=LedgerViews.review(InMemoryLedgerRepository(None)),
        artifacts=artifacts,
        jobs=FakeJobRepository(),
        clock=FixedClock(),
    )

    outcome = await handler.handle(job)

    assert isinstance(outcome, Success)
    assert outcome.result["evidence_measured"] is False
    report = artifacts.files["evidence/test-report.xml"]
    assert 'tests="0" failures="0"' in report
    assert "no integration gate evidence was recorded" in report
    assert "Unmeasured" in artifacts.files["DEMO.md"]
    assert "Verified by gate suite" not in artifacts.files["DEMO.md"]


async def test_an_item_that_ran_no_command_is_named_unmeasured(
    artifacts: InMemoryReviewArtifactWriter,
) -> None:
    job = _make_job()
    handler = ReviewDemoHandler(
        specs=_specs(_notes_spec()),
        ledger=LedgerViews.review(
            InMemoryLedgerRepository(
                None,
                stored=(
                    _gate_results_event(job, "wi-1", ("pytest", 0, "ok")),
                    _gate_results_event(job, "wi-2"),
                ),
            )
        ),
        artifacts=artifacts,
        jobs=FakeJobRepository(),
        clock=FixedClock(),
    )

    outcome = await handler.handle(job)

    assert isinstance(outcome, Success)
    assert outcome.result["evidence_measured"] is False
    assert 'skipped="1"' in artifacts.files["evidence/test-report.xml"]
    assert "no verification commands ran for: wi-2" in artifacts.files["DEMO.md"]


async def test_the_demo_names_the_gates_and_runners_the_build_really_had(
    artifacts: InMemoryReviewArtifactWriter,
) -> None:
    spec = DesignSpec(
        objective="o",
        criteria=(AcceptanceCriterion("AC-1", "g", "w", "t", "f"),),
        nfrs=(),
        constraints=(),
        non_goals=(),
        walking_skeleton="s",
    )
    job = _make_job()
    item = replace(
        _make_job(kind="build.implement", phase=Phase.BUILD, work_item_id="wi-1"),
        payload={"acceptance_ids": ["AC-1"]},
    )
    ledger = InMemoryLedgerRepository(
        None, stored=(_gate_results_event(job, "wi-1", ("uv run pytest a.py", 0, "")),)
    )
    handler = ReviewDemoHandler(
        specs=_specs(spec),
        ledger=LedgerViews.review(ledger),
        artifacts=artifacts,
        jobs=FakeJobRepository([item, replace(item, id=uuid4(), payload={})]),
        clock=FixedClock(),
        declared=DeclaredRunner.from_config(
            {"gates": {"test_command": "uv run pytest", "working_directory": "backend"}}
        ),
    )

    assert isinstance(await handler.handle(job), Success)

    assert "`uv run pytest a.py` passed" in artifacts.files["DEMO.md"]
    assert "(cd backend && uv run pytest)" in artifacts.files["run-it.sh"]
    tree = WorktreeNaming(PROJECT, 1).worktree_subpath("integration")
    assert tree in artifacts.files["run-it.sh"]


@pytest.mark.parametrize(
    ("findings", "verdict"),
    [
        ((), "passed"),
        (
            (
                AutomatedFinding(
                    category="code_review",
                    text="Whole-suite check failed (pytest -q): boom",
                    severity=Severity.HIGH,
                    ambiguity=Ambiguity.CLEAR,
                ),
            ),
            "failed",
        ),
    ],
)
async def test_the_demo_says_how_the_whole_suite_fared(
    artifacts: InMemoryReviewArtifactWriter,
    findings: tuple[AutomatedFinding, ...],
    verdict: str,
) -> None:
    spec = DesignSpec(
        objective="Ship",
        constraints=(),
        non_goals=(),
        criteria=(AcceptanceCriterion("AC-1", "g", "w", "t", "f"),),
        nfrs=(),
        walking_skeleton="skeleton",
    )
    handler = ReviewDemoHandler(
        specs=_specs(spec),
        ledger=LedgerViews.review(InMemoryLedgerRepository(None)),
        artifacts=artifacts,
        jobs=FakeJobRepository(),
        clock=FixedClock(),
        automated_reviewer=ScriptedAutomatedReviewRunner(default=findings),
        declared=DeclaredRunner(review_command="pytest -q"),
    )

    outcome = await handler.handle(_make_job())

    assert isinstance(outcome, Success)
    demo = artifacts.files["DEMO.md"]
    assert f"`pytest -q` on the integration branch {verdict}." in demo
