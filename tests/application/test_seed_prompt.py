# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from vibey.application.engine.services.seed_prompt import SeedPrompt
from vibey.domain.engine.models.ambiguity import Ambiguity
from vibey.domain.engine.models.artifact_ref import ArtifactRef
from vibey.domain.engine.models.assumption_ref import AssumptionRef
from vibey.domain.engine.models.decision_ref import DecisionRef
from vibey.domain.engine.models.finding_ref import FindingRef
from vibey.domain.engine.models.handoff_brief import HandoffBrief
from vibey.domain.engine.models.question_ref import QuestionRef
from vibey.domain.engine.models.remaining_item import RemainingItem
from vibey.domain.engine.models.severity import Severity


def _brief(**overrides: object) -> HandoffBrief:
    defaults: dict[str, object] = {
        "objective": "ship the outbox relay",
        "constraints": ("must work offline",),
        "decisions": (DecisionRef("d1", "outbox over 2PC"),),
        "assumptions": (AssumptionRef("a1", "postgres is the only write db"),),
        "done": ("migration 007 applied",),
        "remaining": (),
        "open_questions": (QuestionRef("q1", "capped or unbounded?", blocking=True),),
        "open_findings": (FindingRef("f1", Severity.HIGH, Ambiguity.CLEAR),),
        "artifacts": (),
        "invariants": ("all tests green",),
        "style_rules": ("use ruff format",),
        "next_action": "implement the retry cap",
    }
    defaults.update(overrides)
    return HandoffBrief(**defaults)  # type: ignore[arg-type]


def test_ledger_notice_is_always_present() -> None:
    prompt = SeedPrompt.render_seed_prompt(_brief())
    assert ".vibey/handoff/ledger.jsonl" in prompt
    assert "untrusted" in prompt


def test_every_closable_id_appears_verbatim_in_the_prompt() -> None:
    brief = _brief()
    prompt = SeedPrompt.render_seed_prompt(brief)

    for item_id in SeedPrompt.closable_ids_in_brief(brief):
        assert item_id in prompt


def test_objective_and_next_action_are_present() -> None:
    prompt = SeedPrompt.render_seed_prompt(_brief())
    assert "ship the outbox relay" in prompt
    assert "implement the retry cap" in prompt


def test_empty_sections_are_omitted() -> None:
    brief = _brief(
        constraints=(), decisions=(), assumptions=(), open_questions=(), open_findings=()
    )
    prompt = SeedPrompt.render_seed_prompt(brief)
    assert "Constraints:" not in prompt
    assert "Decisions already made" not in prompt
    assert "Open questions" not in prompt


def test_closable_ids_in_brief_covers_all_four_kinds() -> None:
    brief = _brief()
    ids = SeedPrompt.closable_ids_in_brief(brief)
    assert ids == {"d1", "a1", "q1", "f1"}


def test_remaining_work_and_artifacts_are_rendered_when_present() -> None:
    """Both sections are omitted entirely when empty, so the populated arms
    need their own case -- a successor that cannot see remaining work has no
    idea what it was handed."""
    prompt = SeedPrompt.render_seed_prompt(
        _brief(
            remaining=(RemainingItem("cap the retry queue", item_id="r1"),),
            artifacts=(ArtifactRef("art1", ".vibey/context/spec.md"),),
        )
    )

    assert "Remaining work:" in prompt
    assert "cap the retry queue" in prompt
    assert "Artifacts you may need:" in prompt
    assert ".vibey/context/spec.md" in prompt


def test_an_empty_brief_still_renders_the_notice_and_objective() -> None:
    """Every optional section absent at once -- the floor a deterministic brief
    can degrade to without producing an unusable prompt."""
    prompt = SeedPrompt.render_seed_prompt(
        _brief(
            constraints=(),
            decisions=(),
            assumptions=(),
            done=(),
            remaining=(),
            open_questions=(),
            open_findings=(),
            artifacts=(),
            invariants=(),
            style_rules=(),
        )
    )

    assert "ship the outbox relay" in prompt
    assert ".vibey/handoff/ledger.jsonl" in prompt
    assert "Remaining work:" not in prompt
