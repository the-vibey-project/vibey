# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
import dataclasses
from datetime import UTC, datetime
from uuid import uuid4

from vibey.domain.engine.contracts.handoff_envelope import HandoffEnvelope
from vibey.domain.engine.models.ambiguity import Ambiguity
from vibey.domain.engine.models.artifact_ref import ArtifactRef
from vibey.domain.engine.models.assumption_ref import AssumptionRef
from vibey.domain.engine.models.decision_ref import DecisionRef
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.finding_ref import FindingRef
from vibey.domain.engine.models.gate_mode import GateMode
from vibey.domain.engine.models.gate_result import GateResult
from vibey.domain.engine.models.gate_rule import GateRule
from vibey.domain.engine.models.handoff_brief import HandoffBrief
from vibey.domain.engine.models.handoff_reason import HandoffReason
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.question_ref import QuestionRef
from vibey.domain.engine.models.remaining_item import RemainingItem
from vibey.domain.engine.models.repo_state import RepoState
from vibey.domain.engine.models.severity import Severity
from vibey.domain.engine.models.violation import Violation
from vibey.domain.engine.services.budget_ledger import BudgetLedger as BudgetSnapshot
from vibey.domain.engine.services.ledger_ref import LedgerRef

NOW = datetime(2026, 1, 1, tzinfo=UTC)


def _empty_brief(**overrides: object) -> HandoffBrief:
    defaults: dict[str, object] = {
        "objective": "build the thing",
        "constraints": (),
        "decisions": (),
        "assumptions": (),
        "done": (),
        "remaining": (),
        "open_questions": (),
        "open_findings": (),
        "artifacts": (),
        "invariants": (),
        "style_rules": (),
        "next_action": "keep going",
    }
    defaults.update(overrides)
    return HandoffBrief(**defaults)  # type: ignore[arg-type]


def test_handoff_brief_constructs_with_populated_refs() -> None:
    brief = _empty_brief(
        constraints=("must work offline",),
        decisions=(DecisionRef("d1", "outbox over 2PC"),),
        assumptions=(AssumptionRef("a1", "postgres is the only write db"),),
        remaining=(RemainingItem("wire retry policy", item_id="r1"),),
        open_questions=(QuestionRef("q1", "capped or unbounded?", blocking=False),),
        open_findings=(FindingRef("f1", Severity.HIGH, Ambiguity.NEEDS_CLARIFICATION),),
        artifacts=(ArtifactRef("art1", "migrations/007_outbox.sql"),),
    )

    assert brief.constraints == ("must work offline",)
    assert brief.decisions[0].decision_id == "d1"
    assert brief.open_findings[0].severity is Severity.HIGH


def test_gate_result_ok_true_has_no_violations_by_convention() -> None:
    result = GateResult(
        ok=True,
        mode=GateMode.STRICT,
        attempts=1,
        violations=(),
        rules_run=tuple(GateRule),
    )
    assert result.ok is True
    assert result.violations == ()


def test_gate_result_violation_carries_rule_and_item() -> None:
    violation = Violation(rule=GateRule.R2_QUESTIONS, item_id="q1", detail="missing")
    result = GateResult(
        ok=False,
        mode=GateMode.STRICT,
        attempts=1,
        violations=(violation,),
        rules_run=(GateRule.R2_QUESTIONS,),
    )
    assert result.violations[0].item_id == "q1"


def test_full_envelope_constructs_and_round_trips_via_replace() -> None:
    budget = BudgetSnapshot(turns_spent=5, dollars_spent=1.5, max_turns=60, max_dollars=40.0)
    envelope = HandoffEnvelope(
        schema_version=1,
        handoff_id=uuid4(),
        project_id=uuid4(),
        cycle=1,
        phase=Phase.BUILD,
        from_engine=EngineId.CLAUDELOOP,
        to_engine=EngineId.CODEXLOOP,
        reason=HandoffReason.CAPACITY,
        produced_at=NOW,
        brief=_empty_brief(),
        repo_state=RepoState(
            branch="vibey/c1/item-001",
            head_sha="deadbeef",
            worktree_path=".vibey/worktrees/c1-item-001",
            dirty_paths=(),
            last_savepoint="deadbeef",
            integration_branch="vibey/c1/integration",
        ),
        ledger_ref=LedgerRef(
            uri="handoff/ledger.jsonl", from_seq=1, to_seq=10, event_count=10, digest="abc"
        ),
        budget=budget,
        gate=GateResult(ok=True, mode=GateMode.STRICT, attempts=1, violations=(), rules_run=()),
    )

    rotated = dataclasses.replace(envelope, to_engine=EngineId.CLAUDELOOP)

    assert envelope.to_engine is EngineId.CODEXLOOP
    assert rotated.to_engine is EngineId.CLAUDELOOP
    assert rotated.brief == envelope.brief  # unaffected fields survive the replace


def test_a_ledger_ref_covers_exactly_the_events_it_is_given() -> None:
    from uuid import uuid4

    from vibey.domain.engine.models.event_kind import EventKind
    from vibey.domain.engine.models.ledger_event import LedgerEvent
    from vibey.domain.engine.models.provenance import Provenance
    from vibey.domain.engine.services.ledger import Ledger

    def event(seq: int) -> LedgerEvent:
        return LedgerEvent(
            event_id=uuid4(),
            project_id=uuid4(),
            cycle=1,
            phase=Phase.BUILD,
            seq=seq,
            kind=EventKind.BUDGET_SPENT,
            engine_id=None,
            job_id=None,
            causation_id=None,
            correlation_id=uuid4(),
            provenance=Provenance.TRUSTED,
            produced_at=NOW,
            payload={},
            digest=f"d{seq}",
        )

    events = [event(7), event(3), event(5)]
    ref = LedgerRef.covering(events, uri="u")
    assert (ref.uri, ref.from_seq, ref.to_seq, ref.event_count) == ("u", 3, 7, 3)
    assert ref.digest == Ledger.digest_range(events)
    empty = LedgerRef.covering([], uri="u")
    assert (empty.from_seq, empty.to_seq, empty.event_count) == (0, 0, 0)
    assert empty.digest == Ledger.digest_range(())


def test_envelope_from_engine_none_when_synthesized() -> None:
    budget = BudgetSnapshot(turns_spent=0, dollars_spent=0.0, max_turns=None, max_dollars=None)
    envelope = HandoffEnvelope(
        schema_version=1,
        handoff_id=uuid4(),
        project_id=uuid4(),
        cycle=1,
        phase=Phase.BUILD,
        from_engine=None,
        to_engine=EngineId.CODEXLOOP,
        reason=HandoffReason.FAILURE,
        produced_at=NOW,
        brief=_empty_brief(),
        repo_state=RepoState(
            branch="b",
            head_sha="h",
            worktree_path="w",
            dirty_paths=(),
            last_savepoint=None,
            integration_branch=None,
        ),
        ledger_ref=LedgerRef(uri="u", from_seq=1, to_seq=1, event_count=1, digest="d"),
        budget=budget,
        gate=GateResult(ok=True, mode=GateMode.FORCED, attempts=1, violations=(), rules_run=()),
    )

    assert envelope.from_engine is None
