# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`answer_with`: the `vibey answer` command `vibey gates` prints for each kind of gate.

Every gate kind vibey raises is answered here with the options and default its own handler
raises it with, and the table is held to the source: a kind raised anywhere in `src/vibey`
without a rule, or a rule for a kind nothing raises, fails
`test_every_gate_kind_vibey_raises_has_exactly_one_rule`.
"""

from __future__ import annotations

import ast
import importlib
import shlex
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID, uuid4

import pytest
from typer.testing import CliRunner

import vibey
from vibey.application.engine.contracts.human_gate_record import HumanGateRecord
from vibey.cli.engine.controllers.main import Main
from vibey.cli.engine.services.gate_answer_commands import GateAnswerCommands
from vibey.cli.engine.services.gate_answers import GateAnswers
from vibey.cli.engine.services.grant_answer import GrantAnswer
from vibey.cli.engine.services.interfaces.answer_rule_interface import AnswerRuleInterface
from vibey.cli.engine.services.interfaces.gate_answer_commands_interface import (
    GateAnswerCommandsInterface,
)
from vibey.cli.engine.services.option_answer import OptionAnswer

runner = CliRunner(env={"_TYPER_FORCE_DISABLE_TERMINAL": "1"})
GATE_ID = UUID("0b5c9a4e-1d4c-4c47-9a2a-3c1d2b8f9e10")


def _gate(
    kind: str, options: tuple[str, ...] = (), default_answer: str | None = None
) -> HumanGateRecord:
    return HumanGateRecord(
        gate_id=GATE_ID,
        project_id=uuid4(),
        job_id=None,
        kind=kind,
        prompt="a question",
        options=options,
        default_answer=default_answer,
        answer=None,
        raised_at=datetime(2026, 9, 24, 12, 0, tzinfo=UTC),
        timeout_at=None,
        answered_at=None,
        answered_by=None,
    )


# Each kind with the options and default its handler raises it with, and the exact command.
EVERY_KIND: list[tuple[str, tuple[str, ...], str | None, str]] = [
    ("question", ("a CLI", "Python 3.12"), None, "--defaults"),
    ("approval", ("accept", "changes", "cancel"), None, "--verdict accept"),
    ("deploy_demo_review", ("approve", "request_changes"), "approve", "--verdict approve"),
    ("choice", ("local_only", "deploy"), "local_only", "--choice local_only"),
    (
        "deploy_interview",
        ("accept_defaults", "custom"),
        "accept_defaults",
        "--choice accept_defaults",
    ),
    (
        "publish_interview",
        ("accept_defaults", "custom", "skip"),
        "skip",
        "--choice skip",
    ),
    ("deploy_acceptance", ("accept", "reject"), "reject", "--choice reject"),
    (
        "deploy_failure_triage",
        ("LOOP_DEPLOY_DESIGN", "RETRY_DEPLOY_EXECUTE", "ABORT_DEPLOYMENT"),
        "LOOP_DEPLOY_DESIGN",
        "--choice LOOP_DEPLOY_DESIGN",
    ),
    (
        "deploy_cancel_unreleased",
        ("abandon_keep_resources", "keep_deployment"),
        "keep_deployment",
        "--choice keep_deployment",
    ),
    (
        "deploy_rollback_no_target",
        ("cancel_deployment", "keep_current"),
        "keep_current",
        "--choice keep_current",
    ),
    (
        "deploy_rollback_needs_consent",
        ("loop_deploy_design", "keep_current"),
        "keep_current",
        "--choice keep_current",
    ),
    ("bus_dead_lettered", ("replay", "dismiss"), None, "--choice replay"),
    ("defect", ("requeue", "abandon"), None, "--choice requeue"),
    ("gate_command_unstartable", ("requeue", "abandon"), None, "--choice requeue"),
    ("budget_exhausted", (), None, """--raw '{"max_dollars": N}'"""),
    ("escalation_exhausted", (), None, """--raw '{"max_attempts": N}'"""),
    ("attempts_exhausted", (), None, """--raw '{"max_attempts": N}'"""),
    ("verify_repair_exhausted", (), None, """--raw '{"max_rounds": N}'"""),
    ("integrate_repair_exhausted", (), None, """--raw '{"max_rounds": N}'"""),
    ("delivery_exhausted", (), None, "--raw '{}'"),
    ("research_evidence", (), None, "--raw '{}'"),
    ("engine_misconfigured", (), None, "--raw '{}'"),
    ("ultra_needs_cap", (), None, "--raw '{}'"),
    ("media_provider_needed", (), None, "--raw '{}'"),
    ("visual_asset_review", (), None, "--raw '<json>'"),
    ("repair_not_converging", (), None, "--raw '{}'"),
    ("foreign_branch", (), None, "--raw '{}'"),
    ("plan_review", ("build",), None, "--choice build"),
    ("no_usable_engine", (), None, "--raw '{}'"),
    ("model_reply_unreadable", ("requeue", "abandon"), None, "--choice requeue"),
    ("handoff_gate_failed", (), None, "--raw '<json>'"),
    ("failover_gate_failed", (), None, "--raw '<json>'"),
    ("handback_gate_failed", (), None, "--raw '<json>'"),
    ("too_many_wind_downs", (), None, "--raw '<json>'"),
    ("handoff_inputs_missing", (), None, "--raw '<json>'"),
    ("loop_capabilities_unresolved", (), None, "--raw '{}'"),
]


def test_loop_capabilities_unresolved_prints_an_answer_ready_to_paste() -> None:
    """A BUILD run whose capability snapshot cannot be resolved parks (SP-LOOPS Phase 4, R9).
    The fix -- `vibey loops marketplace update NAME`, or the person's `[loops]` -- happens
    outside vibey; nothing reads the answer, which retries the job."""
    from vibey.domain.engine.services.job import Job

    assert Job.LOOP_CAPABILITIES_GATE_KIND == "loop_capabilities_unresolved"
    assert GateAnswers.answer_rules()[Job.LOOP_CAPABILITIES_GATE_KIND] is GateAnswers.any_answer()
    gate = _gate(Job.LOOP_CAPABILITIES_GATE_KIND)
    assert GateAnswers.gate_answers().command(gate) == f"vibey answer {GATE_ID} --raw '{{}}'"


def test_the_shared_renderer_and_every_rule_satisfy_their_interfaces() -> None:
    assert isinstance(GateAnswers.gate_answers(), GateAnswerCommandsInterface)
    for rule in GateAnswers.answer_rules().values():
        assert isinstance(rule, AnswerRuleInterface)


def test_every_rule_in_the_table_is_exercised_below() -> None:
    assert {kind for kind, *_ in EVERY_KIND} == set(GateAnswers.answer_rules())


@pytest.mark.parametrize(
    ("kind", "options", "default_answer", "arguments"),
    EVERY_KIND,
    ids=[entry[0] for entry in EVERY_KIND],
)
def test_every_kind_is_answered_with_its_exact_command(
    kind: str, options: tuple[str, ...], default_answer: str | None, arguments: str
) -> None:
    command = GateAnswers.gate_answers().command(_gate(kind, options, default_answer))
    assert command == f"vibey answer {GATE_ID} {arguments}"


@pytest.mark.parametrize(
    ("kind", "options", "default_answer", "arguments"),
    EVERY_KIND,
    ids=[entry[0] for entry in EVERY_KIND],
)
def test_every_command_is_one_line_a_shell_splits_back_into_its_words(
    kind: str, options: tuple[str, ...], default_answer: str | None, arguments: str
) -> None:
    gate = _gate(kind, options, default_answer)
    words = shlex.split(GateAnswers.gate_answers().command(gate))
    rule = GateAnswers.gate_answers().rule(kind)
    assert words == ["vibey", "answer", str(GATE_ID), *rule.arguments(gate)]


def test_a_kind_with_no_rule_is_answered_free_form() -> None:
    gate = _gate("a_kind_a_newer_vibey_raises", ("yes", "no"), "yes")
    assert GateAnswers.gate_answers().rule(gate.kind) is GateAnswers.free_form()
    assert GateAnswers.gate_answers().command(gate) == f"vibey answer {GATE_ID} --raw '<json>'"
    assert GateAnswers.gate_answers().rule(gate.kind).fill_in(gate) == (
        "<json> with a JSON object that answers the prompt"
    )


def test_an_option_gate_that_offers_nothing_falls_back_rather_than_inventing_a_value() -> None:
    gate = _gate("approval")
    rule = GateAnswers.gate_answers().rule("approval")
    assert GateAnswers.gate_answers().command(gate) == f"vibey answer {GATE_ID} --raw '<json>'"
    assert rule.fill_in(gate) == "<json> with a JSON object that answers the prompt"


def test_an_option_gate_prefers_its_declared_default_to_its_first_option() -> None:
    gate = _gate("choice", ("deploy", "local_only"), "local_only")
    assert GateAnswers.gate_answers().command(gate).endswith("--choice local_only")
    assert GateAnswers.gate_answers().rule("choice").fill_in(gate) is None


def test_an_option_the_shell_would_split_is_quoted() -> None:
    gate = _gate("choice", ("local only; date",), None)
    command = GateAnswers.gate_answers().command(gate)
    assert command == f"vibey answer {GATE_ID} --choice 'local only; date'"
    assert shlex.split(command)[-1] == "local only; date"


def test_a_grant_names_the_key_its_handler_reads_and_says_what_to_fill_in() -> None:
    gate = _gate("budget_exhausted")
    rule = GateAnswers.gate_answers().rule("budget_exhausted")
    assert rule.arguments(gate) == ("--raw", '{"max_dollars": N}')
    assert rule.fill_in(gate) == "N with the new max_dollars"


def test_answers_that_run_as_printed_ask_nothing_to_be_filled_in() -> None:
    for kind in ("question", "approval", "delivery_exhausted"):
        gate = _gate(kind, ("accept",), None)
        assert GateAnswers.gate_answers().rule(kind).fill_in(gate) is None, kind


def test_the_renderer_is_configurable() -> None:
    commands = GateAnswerCommands(
        {"approval": GrantAnswer("max_turns", placeholder="TURNS")},
        fallback=OptionAnswer("--choice", fallback=GateAnswers.free_form()),
        program=("uv", "run", "vibey", "answer"),
    )
    assert commands.command(_gate("approval")) == (
        f"""uv run vibey answer {GATE_ID} --raw '{{"max_turns": TURNS}}'"""
    )
    assert commands.command(_gate("other", ("go",))) == f"uv run vibey answer {GATE_ID} --choice go"


@pytest.mark.parametrize("placeholder", ['{"max_dollars": N}', "<json>"])
def test_a_placeholder_pasted_unfilled_is_refused_not_sent(placeholder: str) -> None:
    """A placeholder is not JSON, so `vibey answer` refuses it before touching a gate."""
    result = runner.invoke(Main.app, ["answer", str(uuid4()), "--raw", placeholder])
    assert result.exit_code == 2
    assert "--raw must be valid JSON" in result.output


# -- the table against the source ---------------------------------------------------------------


def _called_name(func: ast.expr) -> str | None:
    if isinstance(func, ast.Name):
        return func.id
    if isinstance(func, ast.Attribute):
        return func.attr
    return None


def _module_name(root: Path, path: Path) -> str:
    parts = path.relative_to(root).with_suffix("").parts
    if parts[-1] == "__init__":
        parts = parts[:-1]
    return ".".join(("vibey", *parts))


def _raised_gate_kinds() -> set[str]:
    """Every gate kind a `HumanGateRequest(...)` in `src/vibey` names. A literal is read as
    written, a name or `Class.NAME` from the module that uses it; `kind=gate.kind` re-raises a gate that
    already exists and names nothing new. Anything else cannot be read here, and fails."""
    root = Path(vibey.__file__).resolve().parent
    kinds: set[str] = set()
    unread: list[str] = []
    for path in sorted(root.rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call) or _called_name(node.func) != "HumanGateRequest":
                continue
            named = [keyword.value for keyword in node.keywords if keyword.arg == "kind"]
            kind = named[0] if named else (node.args[0] if node.args else None)
            if isinstance(kind, ast.Constant) and isinstance(kind.value, str):
                kinds.add(kind.value)
            elif isinstance(kind, ast.Name):
                kinds.add(getattr(importlib.import_module(_module_name(root, path)), kind.id))
            elif isinstance(kind, ast.Attribute) and kind.attr == "kind":
                continue
            elif isinstance(kind, ast.Attribute) and isinstance(kind.value, ast.Name):
                # `Owner.KIND_CONSTANT`: a class attribute of a class the module can name.
                module = importlib.import_module(_module_name(root, path))
                owner = getattr(module, kind.value.id, None)
                if owner is None:  # imported lazily, inside the method that raises the gate
                    lazy = next(
                        imported.module
                        for imported in ast.walk(tree)
                        if isinstance(imported, ast.ImportFrom)
                        and imported.module
                        and any(alias.name == kind.value.id for alias in imported.names)
                    )
                    owner = getattr(importlib.import_module(lazy), kind.value.id)
                kinds.add(getattr(owner, kind.attr))
            else:
                unread.append(f"{path.relative_to(root)}:{node.lineno}")
    assert unread == [], f"gate kinds this test cannot read: {unread}"
    return kinds


def test_every_gate_kind_vibey_raises_has_exactly_one_rule() -> None:
    raised = _raised_gate_kinds()
    assert {"question", "approval", "budget_exhausted"} <= raised, "the scan found nothing"
    missing = sorted(raised - set(GateAnswers.answer_rules()))
    stale = sorted(set(GateAnswers.answer_rules()) - raised)
    assert missing == [], (
        f"raised with no answer rule in vibey.cli.engine.services.gate_answers: {missing}"
    )
    assert stale == [], f"rules for kinds nothing raises any more: {stale}"


def test_a_timed_out_gate_is_answered_the_way_vibey_answer_answers_it() -> None:
    """`domain/gate_timeout.py` turns a default into an answer for the sweep; it must use
    the same key `vibey answer` sends for that kind, or a timeout would send an answer the
    gate's handler does not read."""
    from vibey.cli.engine.services.gate_answers import GateAnswers
    from vibey.domain.engine.services.gate_timeout_policy import GateTimeoutPolicy

    for kind, key in GateTimeoutPolicy.DEFAULT_ANSWER_KEYS.items():
        assert GateAnswers.answer_rules()[kind] is (
            GateAnswers.verdict() if key == "verdict" else GateAnswers.choice()
        ), kind
