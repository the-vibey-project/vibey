# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from tests.application.fakes import FakeJobRepository
from tests.fakes.design import InMemoryDesignSpecRepository
from tests.fakes.ledger import LedgerViews
from tests.fakes.ledger_repository import InMemoryLedgerRepository
from tests.fakes.projects import InMemoryProjectRepository
from tests.fakes.review import InMemoryReviewArtifactWriter, ScriptedAutomatedReviewRunner
from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.contracts.project_record import ProjectRecord
from vibey.application.engine.models.automated_finding import AutomatedFinding
from vibey.application.engine.models.success import Success
from vibey.application.engine.services.interfaces.clock_interface import ClockInterface
from vibey.application.engine.services.review_demo_handler import ReviewDemoHandler
from vibey.domain.engine.models.acceptance_criterion import AcceptanceCriterion
from vibey.domain.engine.models.ambiguity import Ambiguity
from vibey.domain.engine.models.effort import Effort
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.job_state import JobState
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.severity import Severity
from vibey.domain.engine.services.design_spec import DesignSpec

NOW = datetime(2026, 8, 15, tzinfo=UTC)


class FixedClock(ClockInterface):
    def now(self) -> datetime:
        return NOW


def _make_job() -> JobRecord:
    return JobRecord(
        id=uuid4(),
        project_id=uuid4(),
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
        max_attempts=7,
        run_after=NOW,
        lease_owner=None,
        lease_expires_at=None,
        assigned_engine=None,
        last_error=None,
        created_at=NOW,
        updated_at=NOW,
    )


async def test_review_demo_runs_automated_reviews_and_pre_triages_findings(
    tmp_path: Path,
) -> None:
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
    automated_findings = (
        AutomatedFinding(
            category="security",
            text="Insecure temp file permissions in storage module.",
            severity=Severity.HIGH,
            ambiguity=Ambiguity.CLEAR,
        ),
        AutomatedFinding(
            category="code_review",
            text="Unused variable in notes repository.",
            severity=Severity.LOW,
            ambiguity=Ambiguity.CLEAR,
        ),
    )
    job = _make_job()
    project = ProjectRecord(job.project_id, "p", tmp_path, Phase.REVIEW, 1, 3, {}, NOW, NOW)
    specs = InMemoryDesignSpecRepository()
    specs.specs[(job.project_id, job.cycle)] = spec
    ledger = InMemoryLedgerRepository(None)
    artifacts = InMemoryReviewArtifactWriter(InMemoryProjectRepository(stored=[project]))
    jobs = FakeJobRepository()
    automated_runner = ScriptedAutomatedReviewRunner(default=automated_findings)

    handler = ReviewDemoHandler(
        specs=specs,
        ledger=LedgerViews.review(ledger),
        artifacts=artifacts,
        jobs=jobs,
        clock=FixedClock(),
        automated_reviewer=automated_runner,
    )

    outcome = await handler.handle(job)
    assert isinstance(outcome, Success)

    # Verify FindingRaised events were emitted for both automated findings
    finding_events = [e.payload for e in ledger.events if e.kind == EventKind.FINDING_RAISED]
    assert len(finding_events) == 2
    sec_finding = next(f for f in finding_events if f.get("category") == "security")
    assert sec_finding["severity"] == Severity.HIGH.value
    assert sec_finding["ambiguity"] == Ambiguity.CLEAR.value
    assert "Insecure temp file permissions" in str(sec_finding["text"])

    code_finding = next(f for f in finding_events if f.get("category") == "code_review")
    assert code_finding["severity"] == Severity.LOW.value
    assert code_finding["ambiguity"] == Ambiguity.CLEAR.value
    assert "Unused variable" in str(code_finding["text"])

    # Verify deltas.md contains the automated pre-triaged findings before human review
    deltas_md = artifacts.files["deltas.md"]
    assert "Insecure temp file permissions" in deltas_md
    assert "Unused variable" in deltas_md
    assert "high" in deltas_md.lower()
    assert "clear" in deltas_md.lower()
