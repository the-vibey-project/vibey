# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Unit tests for the pure hub chat parser and turn renderer (`domain/hub_chat.py`)."""

from __future__ import annotations

from uuid import UUID

import pytest

from vibey.domain.engine.models.chat_intent import ChatIntent
from vibey.domain.engine.models.lifecycle_invalid import LifecycleInvalid
from vibey.domain.engine.services.hub_chat import HubChat
from vibey.domain.engine.services.interfaces.hub_chat_interface import HubChatInterface

PID = UUID("11111111-1111-4111-8111-111111111111")
OTHER_PID = UUID("22222222-2222-4222-8222-222222222222")
GID = UUID("33333333-3333-4333-8333-333333333333")


def test_hub_chat_satisfies_protocol() -> None:
    chat = HubChat()
    assert isinstance(chat, HubChatInterface)
    assert isinstance(HubChat.hub_chat(), HubChatInterface)
    specs = chat.slash_commands()
    assert specs == HubChat.CHAT_SLASH_COMMANDS
    assert specs[0].as_dict()["slash"] == "projects"
    help_text = chat.help_text()
    assert "/projects" in help_text
    assert "/abandon" in help_text


def test_parse_rejects_empty_and_overlong_messages() -> None:
    with pytest.raises(LifecycleInvalid, match="write a message"):
        HubChat.hub_chat().parse("   ")
    with pytest.raises(LifecycleInvalid, match="at most"):
        HubChat.hub_chat().parse("x" * (HubChat.MAX_CHAT_MESSAGE_CHARS + 1))


def test_parse_slash_commands() -> None:
    assert HubChat.hub_chat().parse("/help", project_id=PID).kind == "help"
    assert HubChat.hub_chat().parse("/?").kind == "help"
    assert HubChat.hub_chat().parse("/").kind == "help"
    assert HubChat.hub_chat().parse("/projects").kind == "projects"
    assert HubChat.hub_chat().parse("/loops").kind == "loops"
    assert HubChat.hub_chat().parse("/lanes").kind == "lanes"
    assert HubChat.hub_chat().parse("/doctor").kind == "doctor"

    gates_all = HubChat.hub_chat().parse("/gates")
    assert gates_all.kind == "gates" and gates_all.project_id is None
    gates_pid = HubChat.hub_chat().parse(f"/gates {PID}")
    assert gates_pid.project_id == PID
    with pytest.raises(LifecycleInvalid, match="not a valid UUID"):
        HubChat.hub_chat().parse("/gates not-a-uuid")

    assert HubChat.hub_chat().parse("/status", project_id=PID).project_id == PID
    assert HubChat.hub_chat().parse(f"/status {OTHER_PID}", project_id=PID).project_id == OTHER_PID
    with pytest.raises(LifecycleInvalid, match="select a project"):
        HubChat.hub_chat().parse("/status")
    with pytest.raises(LifecycleInvalid, match="not a valid UUID"):
        HubChat.hub_chat().parse("/status bad-uuid")

    assert HubChat.hub_chat().parse("/budget", project_id=PID).kind == "budget"
    assert HubChat.hub_chat().parse("/queue", project_id=PID).kind == "queue"
    assert HubChat.hub_chat().parse("/start", project_id=PID).kind == "start_work"
    assert HubChat.hub_chat().parse("/pause", project_id=PID).kind == "pause_work"
    assert HubChat.hub_chat().parse("/stop", project_id=PID).kind == "pause_work"

    with pytest.raises(LifecycleInvalid, match="unknown command `/bogus`"):
        HubChat.hub_chat().parse("/bogus")


def test_parse_ledger_slash_variations() -> None:
    bare = HubChat.hub_chat().parse("/ledger", project_id=PID)
    assert bare.kind == "ledger" and bare.project_id == PID and bare.text is None

    with_uuid_only = HubChat.hub_chat().parse(f"/ledger {OTHER_PID}")
    assert with_uuid_only.project_id == OTHER_PID and with_uuid_only.text is None

    with_uuid_and_text = HubChat.hub_chat().parse(f"/ledger {OTHER_PID} GateRaised")
    assert with_uuid_and_text.project_id == OTHER_PID and with_uuid_and_text.text == "GateRaised"

    with_text_and_fallback = HubChat.hub_chat().parse("/ledger GateAnswered", project_id=PID)
    assert (
        with_text_and_fallback.project_id == PID and with_text_and_fallback.text == "GateAnswered"
    )


def test_parse_new_and_ask_slash() -> None:
    with pytest.raises(LifecycleInvalid, match="usage: `/new"):
        HubChat.hub_chat().parse("/new")

    named = HubChat.hub_chat().parse("/new demo-app build a cli calculator")
    assert named.kind == "start_project"
    assert named.name == "demo-app"
    assert named.intake == "build a cli calculator"

    name_only = HubChat.hub_chat().parse("/new demo-only")
    assert name_only.name == "demo-only" and name_only.intake == ""

    asked = HubChat.hub_chat().parse("/ask Build a clean markdown parser!")
    assert asked.kind == "start_project"
    assert asked.name == "build-a-clean-markdown"
    assert asked.intake == "Build a clean markdown parser!"

    symbols_only = HubChat.hub_chat().parse("/ask !!!")
    assert symbols_only.name == "task"

    long_word = HubChat.hub_chat().parse("/ask " + ("a" * 60))
    assert len(long_word.name or "") == 48


def test_an_ask_names_its_project_from_its_first_paragraph_only() -> None:
    """SP-ACP Task 3 review B-12: an ACP prompt sends what was typed, a blank line, then any
    attached resource; the name comes from what was typed, never from the attachment, however
    few words were typed. The whole message is still the project's description."""
    asked = HubChat.hub_chat().parse("/ask parser\n\nimport os, sys and the attached file")
    assert asked.name == "parser"
    assert asked.intake == "parser\n\nimport os, sys and the attached file"

    lines = HubChat.hub_chat().parse("/ask a markdown\nparser please\n\nATTACHED")
    assert lines.name == "a-markdown-parser-please"


def test_parse_abandon_slash() -> None:
    with pytest.raises(LifecycleInvalid, match="select a project"):
        HubChat.hub_chat().parse("/abandon no longer needed")

    with pytest.raises(LifecycleInvalid, match="give a reason"):
        HubChat.hub_chat().parse(f"/abandon {PID} --dry-run")

    preview = HubChat.hub_chat().parse("/abandon obsolete spike", project_id=PID)
    assert preview.kind == "abandon_project"
    assert preview.project_id == PID
    assert preview.reason == "obsolete spike"
    assert preview.dry_run is True

    confirmed = HubChat.hub_chat().parse(
        f"/abandon {OTHER_PID} --confirm superseded by v2", project_id=PID
    )
    assert confirmed.project_id == OTHER_PID
    assert confirmed.reason == "superseded by v2"
    assert confirmed.dry_run is False


def test_parse_answer_slash_and_gate_answers() -> None:
    with pytest.raises(LifecycleInvalid, match="usage: `/answer"):
        HubChat.hub_chat().parse("/answer")
    with pytest.raises(LifecycleInvalid, match="usage: `/answer"):
        HubChat.hub_chat().parse(f"/answer {GID}")
    with pytest.raises(LifecycleInvalid, match="specify which gate UUID"):
        HubChat.hub_chat().parse("/answer accept")

    open_gate = {
        "gate_id": str(GID),
        "project_id": str(PID),
        "kind": "approval",
        "prompt": "Ship it?",
        "options": ["accept", "changes"],
    }
    by_uuid_matched = HubChat.hub_chat().parse(f"/answer {GID} accept", open_gates=[open_gate])
    assert by_uuid_matched.gate_id == GID
    assert by_uuid_matched.answer == {"verdict": "accept"}

    by_uuid_unlisted = HubChat.hub_chat().parse(f"/answer {GID} accept", open_gates=[])
    assert by_uuid_unlisted.gate_id == GID
    assert by_uuid_unlisted.answer is None
    assert by_uuid_unlisted.raw_answer == "accept"

    single_open_word = HubChat.hub_chat().parse("/answer accept", open_gates=[open_gate])
    assert single_open_word.gate_id == GID
    assert single_open_word.answer == {"verdict": "accept"}

    single_open_index = HubChat.hub_chat().parse("/reply 2", open_gates=[open_gate])
    assert single_open_index.gate_id == GID
    assert single_open_index.answer == {"verdict": "changes"}

    single_open_out_of_range = HubChat.hub_chat().parse("/reply 9", open_gates=[open_gate])
    assert single_open_out_of_range.answer == {"verdict": "9"}


def test_parse_gate_answer_all_shapes() -> None:
    assert HubChat.hub_chat().parse_gate_answer("approval", '{"verdict": "accept"}') == {
        "verdict": "accept"
    }
    with pytest.raises(LifecycleInvalid, match="valid JSON object"):
        HubChat.hub_chat().parse_gate_answer("approval", "{bad")
    with pytest.raises(LifecycleInvalid, match="valid JSON object"):
        HubChat.hub_chat().parse_gate_answer("approval", "{} extra")
    assert HubChat.hub_chat().parse_gate_answer("question", "defaults") == {"accept_defaults": True}
    with pytest.raises(LifecycleInvalid, match="design question gate"):
        HubChat.hub_chat().parse_gate_answer("question", "something-else")

    assert HubChat.hub_chat().parse_gate_answer("approval", "accept") == {"verdict": "accept"}
    with pytest.raises(LifecycleInvalid, match="verdict options"):
        HubChat.hub_chat().parse_gate_answer("approval", "   ")

    assert HubChat.hub_chat().parse_gate_answer("choice", "local") == {"choice": "local"}
    with pytest.raises(LifecycleInvalid, match="gate's options"):
        HubChat.hub_chat().parse_gate_answer("choice", "")

    assert HubChat.hub_chat().parse_gate_answer("budget_exhausted", "25") == {"max_dollars": 25}
    assert HubChat.hub_chat().parse_gate_answer("budget_exhausted", "12.5") == {"max_dollars": 12.5}
    with pytest.raises(LifecycleInvalid, match="non-negative number"):
        HubChat.hub_chat().parse_gate_answer("budget_exhausted", "abc")
    with pytest.raises(LifecycleInvalid, match="non-negative number"):
        HubChat.hub_chat().parse_gate_answer("budget_exhausted", "-5")
    with pytest.raises(LifecycleInvalid, match="non-negative number"):
        HubChat.hub_chat().parse_gate_answer("budget_exhausted", "nan")

    assert HubChat.hub_chat().parse_gate_answer("delivery_exhausted", "retry") == {}
    with pytest.raises(LifecycleInvalid, match="JSON object"):
        HubChat.hub_chat().parse_gate_answer("custom_unknown_kind", "plain-word")


def test_parse_natural_language_shortcuts() -> None:
    assert HubChat.hub_chat().parse("help").kind == "help"
    assert HubChat.hub_chat().parse("projects").kind == "projects"
    assert HubChat.hub_chat().parse("open gates").kind == "gates"
    assert HubChat.hub_chat().parse("loops").kind == "loops"
    assert HubChat.hub_chat().parse("lanes").kind == "lanes"
    assert HubChat.hub_chat().parse("doctor").kind == "doctor"
    assert HubChat.hub_chat().parse("status").kind == "projects"
    assert HubChat.hub_chat().parse("status", project_id=PID).kind == "status"
    assert HubChat.hub_chat().parse("budget", project_id=PID).kind == "budget"
    assert HubChat.hub_chat().parse("queue", project_id=PID).kind == "queue"
    assert HubChat.hub_chat().parse("pause", project_id=PID).kind == "pause_work"
    assert HubChat.hub_chat().parse("resume", project_id=PID).kind == "start_work"
    assert HubChat.hub_chat().parse("what is happening right now", project_id=PID).kind == "status"
    assert (
        HubChat.hub_chat().parse("what is happening right now", project_id=None).kind == "projects"
    )

    open_gate = {
        "gate_id": str(GID),
        "project_id": str(PID),
        "kind": "choice",
        "prompt": "Deploy?",
        "options": ["local", "deploy"],
    }
    bare_num = HubChat.hub_chat().parse("1", project_id=PID, open_gates=[open_gate])
    assert bare_num.kind == "answer_gate"
    assert bare_num.answer == {"choice": "local"}

    # Out-of-range bare number falls through to status/projects
    out_of_range = HubChat.hub_chat().parse("9", project_id=PID, open_gates=[open_gate])
    assert out_of_range.kind == "status"


def test_format_gate_prompt_and_summarize_turn() -> None:
    spend_gate = {
        "gate_id": str(GID),
        "project_id": str(PID),
        "kind": "budget_exhausted",
        "prompt": "Raise cap?",
        "options": [],
    }
    plain_gate = {
        "gate_id": str(GID),
        "project_id": str(PID),
        "kind": "approval",
        "prompt": "Approve spec?",
        "options": ["accept", "changes"],
    }
    formatted_spend = HubChat.hub_chat().format_gate_prompt(spend_gate)
    assert formatted_spend["is_spend"] is True
    assert formatted_spend["requires_scope"] == "spend"
    assert formatted_spend["grant_key"] == "max_dollars"

    formatted_plain = HubChat.hub_chat().format_gate_prompt(plain_gate)
    assert formatted_plain["is_spend"] is False
    assert formatted_plain["requires_scope"] == "answer"
    assert formatted_plain["grant_key"] is None

    # Help turn
    help_turn = HubChat.hub_chat().summarize_turn(
        intent=ChatIntent(kind="help"),
        tool_calls=(),
        gates=(),
        project_id=None,
    )
    assert "Commands you can type" in help_turn["reply"]
    assert help_turn["project_id"] is None

    # Empty tool_calls fallback
    empty_turn = HubChat.hub_chat().summarize_turn(
        intent=ChatIntent(kind="projects"),
        tool_calls=(),
        gates=(),
        project_id=PID,
    )
    assert empty_turn["reply"] == "Done."
    assert empty_turn["project_id"] == str(PID)

    # Projects empty vs populated
    no_proj_turn = HubChat.hub_chat().summarize_turn(
        intent=ChatIntent(kind="projects"),
        tool_calls=[{"name": "vibey_projects", "result": []}],
        gates=(),
        project_id=None,
    )
    assert "No projects yet" in no_proj_turn["reply"]

    proj_turn = HubChat.hub_chat().summarize_turn(
        intent=ChatIntent(kind="projects"),
        tool_calls=[
            {
                "name": "vibey_projects",
                "result": [
                    {"name": "alpha", "phase": "BUILD", "open_gates": 2},
                    "non-mapping-ignored",
                ],
            }
        ],
        gates=(),
        project_id=None,
    )
    assert "alpha [BUILD] (2 open gate(s))" in proj_turn["reply"]

    # Status turn
    status_turn = HubChat.hub_chat().summarize_turn(
        intent=ChatIntent(kind="status"),
        tool_calls=[
            {
                "name": "vibey_status",
                "result": {"project": {"name": "alpha", "phase": "REVIEW", "cycle": 2}},
            }
        ],
        gates=[plain_gate],
        project_id=PID,
    )
    assert "alpha is in REVIEW (cycle 2) — 1 open gate(s)." in status_turn["reply"]

    # Gates turn (empty and with spend gate)
    no_gates_turn = HubChat.hub_chat().summarize_turn(
        intent=ChatIntent(kind="gates"),
        tool_calls=[{"name": "vibey_gates", "result": {"gates": []}}],
        gates=(),
        project_id=PID,
    )
    assert no_gates_turn["reply"] == "No open human gates."

    with_gates_turn = HubChat.hub_chat().summarize_turn(
        intent=ChatIntent(kind="gates"),
        tool_calls=[{"name": "vibey_gates", "result": {"gates": [spend_gate, plain_gate]}}],
        gates=[spend_gate, plain_gate],
        project_id=PID,
    )
    assert "[SPEND GATE — requires spend scope]" in with_gates_turn["reply"]

    # Answer gate turn
    ans_turn = HubChat.hub_chat().summarize_turn(
        intent=ChatIntent(kind="answer_gate", gate_id=GID),
        tool_calls=[
            {"name": "vibey_answer_gate", "result": {"gate_id": str(GID), "replayed": True}}
        ],
        gates=(),
        project_id=PID,
    )
    assert "(replayed)" in ans_turn["reply"]

    # Budget, queue, ledger, loops, lanes, doctor, start_project, start_work, abandon_project
    budget_turn = HubChat.hub_chat().summarize_turn(
        intent=ChatIntent(kind="budget"),
        tool_calls=[{"name": "vibey_budget", "result": {"dollars_spent": 4.5, "max_dollars": 10}}],
        gates=(),
        project_id=PID,
    )
    assert "Spend: $4.5 / $10." in budget_turn["reply"]

    queue_turn = HubChat.hub_chat().summarize_turn(
        intent=ChatIntent(kind="queue"),
        tool_calls=[{"name": "vibey_queue", "result": {"entries": [{"id": "1"}]}}],
        gates=(),
        project_id=PID,
    )
    assert "1 job(s) in the queue." in queue_turn["reply"]

    ledger_turn = HubChat.hub_chat().summarize_turn(
        intent=ChatIntent(kind="ledger"),
        tool_calls=[{"name": "vibey_ledger", "result": {"events": [{"seq": 1}]}}],
        gates=(),
        project_id=PID,
    )
    assert "Found 1 ledger event(s)." in ledger_turn["reply"]

    loops_turn = HubChat.hub_chat().summarize_turn(
        intent=ChatIntent(kind="loops"),
        tool_calls=[{"name": "vibey_loops", "result": {"loops": [{"name": "sovereignloop"}]}}],
        gates=(),
        project_id=None,
    )
    assert "1 loop(s) configured." in loops_turn["reply"]

    lanes_turn = HubChat.hub_chat().summarize_turn(
        intent=ChatIntent(kind="lanes"),
        tool_calls=[{"name": "vibey_lanes", "result": {"lanes": []}}],
        gates=(),
        project_id=None,
    )
    assert "0 active lane(s) on this computer." in lanes_turn["reply"]

    doctor_turn = HubChat.hub_chat().summarize_turn(
        intent=ChatIntent(kind="doctor"),
        tool_calls=[
            {
                "name": "vibey_doctor",
                "result": {"checks": [{"name": "database", "mark": "PASS"}]},
            }
        ],
        gates=(),
        project_id=None,
    )
    assert "Hub checks — database: PASS." in doctor_turn["reply"]

    doctor_non_list = HubChat.hub_chat().summarize_turn(
        intent=ChatIntent(kind="doctor"),
        tool_calls=[{"name": "vibey_doctor", "result": {"checks": None}}],
        gates=(),
        project_id=None,
    )
    assert doctor_non_list["reply"] == "Done."

    start_proj_turn = HubChat.hub_chat().summarize_turn(
        intent=ChatIntent(kind="start_project", name="demo"),
        tool_calls=[
            {
                "name": "vibey_start_project",
                "result": {"name": "demo", "outcome": "design job 1"},
            }
        ],
        gates=(),
        project_id=PID,
    )
    assert "Started project `demo`" in start_proj_turn["reply"]

    work_turn = HubChat.hub_chat().summarize_turn(
        intent=ChatIntent(kind="start_work"),
        tool_calls=[{"name": "vibey_start_work", "result": {"message": "worker started"}}],
        gates=(),
        project_id=PID,
    )
    assert work_turn["reply"] == "worker started"

    abandon_dry = HubChat.hub_chat().summarize_turn(
        intent=ChatIntent(kind="abandon_project", dry_run=True),
        tool_calls=[{"name": "vibey_abandon_project", "result": {"dry_run": True}}],
        gates=(),
        project_id=PID,
    )
    assert "Dry run complete" in abandon_dry["reply"]

    abandon_real = HubChat.hub_chat().summarize_turn(
        intent=ChatIntent(kind="abandon_project", dry_run=False),
        tool_calls=[{"name": "vibey_abandon_project", "result": {"dry_run": False}}],
        gates=(),
        project_id=PID,
    )
    assert abandon_real["reply"] == "Project unwound."


@pytest.mark.parametrize(
    ("message", "name", "intake"),
    [
        (
            "use vibey to build me a mobile app for ordering pizza online",
            "mobile-app-for-ordering",
            "build me a mobile app for ordering pizza online",
        ),
        (
            "Please ask vibey to make a markdown parser with tables",
            "markdown-parser-with-tables",
            "make a markdown parser with tables",
        ),
        ("vibey, build a clean parser", "clean-parser", "build a clean parser"),
        (
            "vibey: create the weekly report service",
            "weekly-report-service",
            "create the weekly report service",
        ),
        ("build me a pizza ordering app", "pizza-ordering-app", "build me a pizza ordering app"),
        (
            "Make us a small invoicing tool",
            "small-invoicing-tool",
            "Make us a small invoicing tool",
        ),
    ],
)
def test_a_plain_words_build_request_starts_a_project(message: str, name: str, intake: str) -> None:
    intent = HubChat.hub_chat().parse(message)
    assert intent.kind == "start_project"
    assert intent.tool_name == "vibey_start_project"
    assert intent.name == name
    assert intent.intake == intake


def test_naming_vibey_starts_a_project_even_beside_a_selected_one() -> None:
    intent = HubChat.hub_chat().parse(
        "use vibey to build me a second app for tracking bees", project_id=PID
    )
    assert intent.kind == "start_project"


def test_a_bare_building_verb_inside_a_project_is_not_a_new_project() -> None:
    assert (
        HubChat.hub_chat().parse("make it blue and add a footer", project_id=PID).kind == "status"
    )


@pytest.mark.parametrize(
    "message", ["create gate", "use vibey to go", "vibey, status please", "build it"]
)
def test_a_short_or_unaddressed_request_is_not_a_project(message: str) -> None:
    assert HubChat.hub_chat().parse(message).kind == "projects"


def test_an_attached_resource_never_names_the_project() -> None:
    intent = HubChat.hub_chat().parse(
        "use vibey to build me a parser app now\n\nATTACHED zebra stripes text"
    )
    assert intent.name == "parser-app-now"
    assert intent.intake.endswith("ATTACHED zebra stripes text")


@pytest.mark.parametrize(
    "message",
    [
        "how is it going",
        "How is it going?",
        "how's it going?",
        "progress",
        "what's happening",
        "What is going on?!",
        "catch me up",
        "digest",
    ],
)
def test_a_plain_progress_question_is_the_digest_with_or_without_a_selected_project(
    message: str,
) -> None:
    for selected in (None, PID):
        intent = HubChat.hub_chat().parse(message, project_id=selected)
        assert (intent.kind, intent.tool_name, intent.project_id) == (
            "digest",
            "vibey_digest",
            selected,
        )


def test_the_digest_slash_command_takes_an_optional_project() -> None:
    assert HubChat.hub_chat().parse("/digest").project_id is None
    assert HubChat.hub_chat().parse("/digest", project_id=PID).project_id == PID
    assert HubChat.hub_chat().parse(f"/digest {OTHER_PID}", project_id=PID).project_id == OTHER_PID
    with pytest.raises(LifecycleInvalid, match="not a valid UUID"):
        HubChat.hub_chat().parse("/digest nope")
    assert "/digest" in HubChat.hub_chat().help_text()
    assert {spec.slash: spec.tool_name for spec in HubChat.CHAT_SLASH_COMMANDS}[
        "digest"
    ] == "vibey_digest"


def test_a_digest_turn_replies_with_the_digests_text() -> None:
    told = HubChat.hub_chat().summarize_turn(
        intent=ChatIntent(kind="digest"),
        tool_calls=[{"name": "vibey_digest", "result": {"text": "alpha is in build."}}],
        gates=[],
        project_id=PID,
    )
    assert told["reply"] == "alpha is in build."
    empty = HubChat.hub_chat().summarize_turn(
        intent=ChatIntent(kind="digest"),
        tool_calls=[{"name": "vibey_digest", "result": {}}],
        gates=[],
        project_id=None,
    )
    assert empty["reply"] == "Nothing to report yet."


def test_build_starts_in_build_or_skips_a_projects_design() -> None:
    chat = HubChat.hub_chat()

    new = chat.parse("/build greeter a greeting page")
    here = chat.parse("/build", project_id=PID)
    named = chat.parse(f"/build {PID}")

    assert (new.kind, new.name, new.intake, new.build) == (
        "start_project",
        "greeter",
        "a greeting page",
        True,
    )
    assert (here.kind, here.project_id) == ("skip_design", PID)
    assert (named.kind, named.tool_name) == ("skip_design", "vibey_skip_design")
    for bad in ("/build", "/build greeter"):
        with pytest.raises(LifecycleInvalid):
            chat.parse(bad)


def test_asking_in_plain_words_never_skips_design() -> None:
    intent = HubChat.hub_chat().parse("build me a greeting page without planning")
    assert intent.kind == "start_project" and intent.build is False


def test_the_start_message_says_which_stage_began() -> None:
    def reply(intent: ChatIntent, result: dict[str, object]) -> str:
        turn = HubChat.hub_chat().summarize_turn(
            intent=intent, tool_calls=[{"result": result}], gates=(), project_id=None
        )
        return str(turn["reply"])

    built = reply(
        ChatIntent(kind="start_project", name="g", build=True), {"name": "g", "outcome": "queued"}
    )
    assert "BUILD has begun" in built and "/pause" in built
    assert reply(ChatIntent(kind="skip_design"), {"message": "design skipped"}) == "design skipped"


def test_no_deploy_is_read_only_straight_after_the_project_name() -> None:
    chat = HubChat.hub_chat()

    asked = chat.parse("/build greeter --no-deploy a greeting page")
    task = chat.parse("/build greeter add a --no-deploy flag")

    assert (asked.no_deploy, asked.intake) == (True, "a greeting page")
    assert (task.no_deploy, task.intake) == (False, "add a --no-deploy flag")
    with pytest.raises(LifecycleInvalid):
        chat.parse("/build greeter --no-deploy")
