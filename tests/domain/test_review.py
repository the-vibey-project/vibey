# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from datetime import UTC, datetime
from uuid import uuid4

from vibey.domain.engine.models.acceptance_criterion import AcceptanceCriterion
from vibey.domain.engine.models.ambiguity import Ambiguity
from vibey.domain.engine.models.declared_runner import DeclaredRunner
from vibey.domain.engine.models.deltas_report import DeltasReport
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.finding_ref import FindingRef
from vibey.domain.engine.models.gate_run import GateRun
from vibey.domain.engine.models.item_evidence import ItemEvidence
from vibey.domain.engine.models.ledger_event import LedgerEvent
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.provenance import Provenance
from vibey.domain.engine.models.severity import Severity
from vibey.domain.engine.models.user_verdict import UserVerdict
from vibey.domain.engine.services.design_spec import DesignSpec
from vibey.domain.engine.services.integration_evidence import IntegrationEvidence
from vibey.domain.engine.services.projections import Projections
from vibey.domain.engine.services.review import Review

NOW = datetime(2026, 8, 15, tzinfo=UTC)


def _make_event(
    kind: EventKind,
    payload: dict[str, object],
    *,
    seq: int = 1,
    phase: Phase = Phase.BUILD,
) -> LedgerEvent:
    return LedgerEvent(
        event_id=uuid4(),
        project_id=uuid4(),
        cycle=1,
        phase=phase,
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


def test_review_domain_types() -> None:
    assert Severity.CRITICAL.value == "critical"
    assert Severity.HIGH.value == "high"
    assert Severity.MEDIUM.value == "medium"
    assert Severity.LOW.value == "low"

    assert Ambiguity.CLEAR.value == "clear"
    assert Ambiguity.NEEDS_CLARIFICATION.value == "needs_clarification"

    assert UserVerdict.ACCEPT.value == "accept"
    assert UserVerdict.CHANGES.value == "changes"
    assert UserVerdict.CANCEL.value == "cancel"

    ref = FindingRef("f1", Severity.HIGH, Ambiguity.CLEAR)
    assert ref.finding_id == "f1"
    assert ref.severity == Severity.HIGH
    assert ref.ambiguity == Ambiguity.CLEAR


def test_build_deltas_empty_events() -> None:
    deltas = Projections.build_deltas(())
    assert isinstance(deltas, DeltasReport)
    assert len(deltas.assumptions) == 0
    assert len(deltas.findings) == 0

    md = Review.render_deltas_markdown(deltas)
    assert "No assumptions recorded." in md
    assert "No findings recorded." in md


def test_build_deltas_extracts_assumptions_and_findings() -> None:
    events = (
        _make_event(
            EventKind.ASSUMPTION_STATED,
            {"assumption_id": "a-1", "text": "Assume offline-first storage."},
            seq=1,
            phase=Phase.DESIGN,
        ),
        _make_event(
            EventKind.FINDING_RAISED,
            {
                "finding_id": "f-101",
                "severity": "high",
                "ambiguity": "clear",
                "text": "Header spelling error.",
            },
            seq=2,
            phase=Phase.BUILD,
        ),
        _make_event(
            EventKind.FINDING_RAISED,
            {
                "finding_id": "f-102",
                "severity": "unknown_sev",
                "ambiguity": "unknown_amb",
                "text": "Ambiguous edge case.",
            },
            seq=3,
            phase=Phase.BUILD,
        ),
        _make_event(
            EventKind.FINDING_RESOLVED,
            {"finding_id": "f-101"},
            seq=4,
            phase=Phase.BUILD,
        ),
    )

    deltas = Projections.build_deltas(events)
    assert len(deltas.assumptions) == 1
    assert deltas.assumptions[0].assumption_id == "a-1"
    assert deltas.assumptions[0].text == "Assume offline-first storage."
    assert deltas.assumptions[0].seq == 1

    assert len(deltas.findings) == 2
    f1 = next(f for f in deltas.findings if f.finding_id == "f-101")
    assert f1.severity == Severity.HIGH
    assert f1.ambiguity == Ambiguity.CLEAR
    assert f1.resolved is True

    f2 = next(f for f in deltas.findings if f.finding_id == "f-102")
    assert f2.severity == Severity.LOW  # fallback
    assert f2.ambiguity == Ambiguity.NEEDS_CLARIFICATION  # fallback
    assert f2.resolved is False

    md = Review.render_deltas_markdown(deltas)
    assert "a-1" in md
    assert "Assume offline-first storage." in md
    assert "f-101" in md
    assert "Header spelling error." in md
    assert "f-102" in md
    assert "Ambiguous edge case." in md
    assert "[RESOLVED]" in md


def test_render_demo_markdown() -> None:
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
    md = Review.render_demo_markdown(spec, evidence={"AC-1": "PASSED: test_create_note"})
    assert "# Demo: Deliver notes app" in md
    assert "AC-1" in md
    assert "PASSED: test_create_note" in md


def test_render_demo_markdown_never_claims_a_criterion_it_did_not_measure() -> None:
    """Every criterion used to read "Verified by gate suite." whatever ran."""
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
    md = Review.render_demo_markdown(spec, gate_summary="2 integration gate run(s); 0 failed.")
    assert "Verified by gate suite" not in md
    assert "Not individually evidenced" in md
    assert "## Integration Gate Evidence" in md
    assert "2 integration gate run(s); 0 failed." in md


def test_render_run_it_script() -> None:
    script = Review.render_run_it_script(["pytest", "python -m myapp"])

    assert "pytest\npython -m myapp" in script
    assert 'cd "$root"' in script


def test_run_it_with_nothing_to_run_says_so_and_fails() -> None:
    script = Review.render_run_it_script()

    assert "pytest" not in script
    assert "No test runner is declared" in script and "exit 1" in script


def test_run_it_runs_in_the_tree_that_was_built() -> None:
    script = Review.render_run_it_script(["true"], tree=".vibey/worktrees/ab/1/integration")

    assert 'if [ -d "$root/.vibey/worktrees/ab/1/integration" ]' in script


def test_run_it_runs_each_declared_runner_where_it_lives() -> None:
    declared = DeclaredRunner.from_config(
        {
            "gates": {
                "test_command": "uv run pytest",
                "working_directory": "backend",
                "setup": "uv sync",
                "runners": [{"area": "mobile", "test_command": "npx jest"}],
            }
        }
    )

    assert Review.runner_commands(declared) == (
        "(cd backend && uv sync)",
        "(cd backend && uv run pytest)",
        "npx jest",
    )


def test_a_criterion_shows_the_gates_of_the_items_that_cover_it() -> None:
    evidence = IntegrationEvidence(
        items=(
            ItemEvidence("a", (GateRun("pytest a.py", 0, ""), GateRun("mypy a", 1, ""))),
            ItemEvidence("b", ()),
        )
    )

    found = Review.criterion_evidence({"a": ("c1",), "b": ("c2",), "d": ("c3",)}, evidence)

    assert found == {
        "c1": "Work item `a`, which covers it: `pytest a.py` passed; `mypy a` failed (exit 1).",
        "c2": "Work item `b`, which covers it: no verification command ran.",
        "c3": "Work item `d`, which covers it: no verification command ran.",
    }


def test_render_walkthrough_markdown() -> None:
    spec = DesignSpec(
        objective="Deliver notes app",
        constraints=(),
        non_goals=(),
        criteria=(),
        nfrs=(),
        walking_skeleton="walking skeleton",
    )
    md = Review.render_walkthrough_markdown(
        spec=spec,
        summary="Implemented local storage.",
        work_items=["item-1"],
    )
    assert "# Walkthrough" in md
    assert "Deliver notes app" in md
    assert "Implemented local storage." in md
    assert "item-1" in md

    default_md = Review.render_walkthrough_markdown()
    assert "Delivered changes." in default_md
