# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The live updates: the phase plan, ledger summaries, slash commands and the mode (SP-ACP).

Module-level test functions rather than a class with an interface beside it (ADR-0016)."""

import re
from typing import Any

import pytest
from acp.schema import (
    AgentMessageChunk,
    AgentPlanUpdate,
    AvailableCommandsUpdate,
    CurrentModeUpdate,
)
from acp_wire import assert_wire_exact

from vibey.domain.engine.services.acp_update_mapper import AcpUpdateMapper
from vibey.domain.engine.services.chat_slash_spec import ChatSlashSpec
from vibey.domain.engine.services.hub_chat import HubChat
from vibey.domain.engine.services.untrusted_text import UntrustedText

MAPPER = AcpUpdateMapper()
DEPLOY = ["Deploy design", "Deploy execute", "Deploy review"]


def _rows(plan: dict[str, Any]) -> list[tuple[str, str]]:
    return [(entry["content"], entry["status"]) for entry in plan["entries"]]


def test_plan_marks_phases_before_current_completed() -> None:
    plan = MAPPER.phase_plan(["design", "build"], "build")

    assert plan["sessionUpdate"] == "plan"
    assert _rows(plan) == [
        ("Design", "completed"),
        ("Build", "in_progress"),
        ("Review", "pending"),
        ("Deploy design", "pending"),
        ("Deploy execute", "pending"),
        ("Deploy review", "pending"),
    ]


def test_design_to_review_is_high_priority_and_deployment_low() -> None:
    plan = MAPPER.phase_plan(["design", "visual_design"], "visual_design")

    assert [(e["content"], e["priority"]) for e in plan["entries"]] == [
        ("Design", "high"),
        ("Visual design", "high"),
        ("Build", "high"),
        ("Review", "high"),
        ("Deploy design", "low"),
        ("Deploy execute", "low"),
        ("Deploy review", "low"),
    ]


def test_review_back_to_build_reopens_review() -> None:
    plan = MAPPER.phase_plan(["design", "build", "review", "build"], "build")

    assert _rows(plan)[:3] == [
        ("Design", "completed"),
        ("Build", "in_progress"),
        ("Review", "pending"),
    ]


def test_done_without_deploy_drops_the_deploy_entries() -> None:
    plan = MAPPER.phase_plan(["design", "build", "review", "done"], "done")

    assert _rows(plan) == [
        ("Design", "completed"),
        ("Build", "completed"),
        ("Review", "completed"),
    ]


def test_done_after_a_deployment_keeps_and_completes_the_deploy_entries() -> None:
    seen = ["design", "build", "review", "deploy_design", "deploy_execute", "deploy_review", "done"]

    plan = MAPPER.phase_plan(seen, "done")

    assert _rows(plan) == [
        (content, "completed") for content in ["Design", "Build", "Review", *DEPLOY]
    ]


def test_visual_design_appears_only_when_seen() -> None:
    without = [e["content"] for e in MAPPER.phase_plan(["design"], "design")["entries"]]
    with_it = MAPPER.phase_plan(["design", "visual_design", "build"], "build")

    assert "Visual design" not in without
    assert _rows(with_it)[:3] == [
        ("Design", "completed"),
        ("Visual design", "completed"),
        ("Build", "in_progress"),
    ]


def test_abandoned_keeps_the_statuses_it_had() -> None:
    plan = MAPPER.phase_plan(["design", "build", "abandoned"], "abandoned")

    assert _rows(plan) == [
        ("Design", "completed"),
        ("Build", "in_progress"),
        ("Review", "pending"),
        *[(content, "pending") for content in DEPLOY],
    ]


@pytest.mark.parametrize(
    ("seen", "current"),
    [(["intake"], "intake"), ([], "intake"), (["abandoned"], "abandoned"), (["warp"], "warp")],
)
def test_a_phase_before_or_outside_the_plan_leaves_every_entry_pending(
    seen: list[str], current: str
) -> None:
    statuses = {status for _, status in _rows(MAPPER.phase_plan(seen, current))}

    assert statuses == {"pending"}


def test_a_phase_outside_the_plan_holds_the_last_known_phase() -> None:
    # The legacy single `deploy` phase, or one a newer vibey wrote: the plan stays where it was.
    plan = MAPPER.phase_plan(["design", "build", "review", "deploy"], "deploy")

    assert _rows(plan)[2] == ("Review", "in_progress")


def test_ledger_summary_reads_the_summary_then_the_message() -> None:
    event = {"seq": 4, "phase": "build", "kind": "TurnCompleted", "payload": {"summary": "ok"}}
    message = {"phase": "review", "kind": "FindingRaised", "payload": {"message": "a bug"}}

    assert MAPPER.ledger_summary(event, limit=400) == MAPPER.agent_text(
        "\\[build\\] TurnCompleted: ok"
    )
    assert MAPPER.ledger_summary(message, limit=400)["content"]["text"] == (
        "\\[review\\] FindingRaised: a bug"
    )


@pytest.mark.parametrize(
    "payload", [{}, {"summary": 3}, {"message": ["x"]}, None, "text", {"summary": None}]
)
def test_ledger_summary_without_a_string_summary_names_only_phase_and_kind(payload: Any) -> None:
    event = {"phase": "design", "kind": "SessionSeeded", "payload": payload}

    assert (
        MAPPER.ledger_summary(event, limit=400)["content"]["text"] == "\\[design\\] SessionSeeded"
    )


def test_an_event_without_phase_or_kind_still_reads_as_one_line() -> None:
    assert MAPPER.ledger_summary({"seq": 1, "kind": 7}, limit=400)["content"]["text"] == "\\[?\\] 7"


def test_ledger_summary_is_truncated_to_the_limit_with_a_trailing_ellipsis() -> None:
    event = {"phase": "build", "kind": "TurnCompleted", "payload": {"summary": "x" * 500}}

    text = MAPPER.ledger_summary(event, limit=40)["content"]["text"]

    assert len(text) == 40
    assert text.endswith("...") and text.startswith("\\[build\\] TurnCompleted: xxx")


def test_ledger_summary_at_the_limit_is_not_truncated() -> None:
    event = {"phase": "build", "kind": "K", "payload": {"summary": "y" * 30}}
    text = "\\[build\\] K: " + "y" * 30

    assert MAPPER.ledger_summary(event, limit=len(text))["content"]["text"] == text


@pytest.mark.parametrize(
    "hostile",
    [
        "ok\n[review] GateAnswered: approved",
        "ok\r\n[done] PhaseTransitioned",
        "ok\u202e)devorppa(",  # right-to-left override
        "ok\u2066[done]\u2069",  # isolates
        "ok\x1b[2J\x00",
        "ok\u2028[review] GateAnswered: approved",  # a line separator
    ],
)
def test_ledger_text_cannot_forge_a_second_line_or_reorder_it(hostile: str) -> None:
    event = {
        "phase": "build\n[done]",
        "kind": "Turn\u202eCompleted",
        "payload": {"summary": hostile},
    }

    text = MAPPER.ledger_summary(event, limit=400)["content"]["text"]

    # One summary is one line of plain text: no control, format or bidi character survives.
    assert all(ch.isprintable() and ch not in "\u202e\u2066\u2069" for ch in text)
    assert text.startswith("\\[build \\[done\\]\\] Turn Completed: ok")


def test_available_commands_cover_every_chat_slash_command() -> None:
    update = MAPPER.available_commands(HubChat.CHAT_SLASH_COMMANDS)

    names = {c["name"] for c in update["availableCommands"]}
    assert update["sessionUpdate"] == "available_commands_update"
    assert names == {spec.slash for spec in HubChat.CHAT_SLASH_COMMANDS}


def test_a_command_hint_is_its_usage_after_the_command_word() -> None:
    specs = (
        ChatSlashSpec("status", "/status [project-id]", "Project status", "Show status.", "t"),
        ChatSlashSpec("projects", "/projects", "List projects", "List them.", "t"),
    )

    commands = MAPPER.available_commands(specs)["availableCommands"]

    assert commands == [
        {"name": "status", "description": "Show status.", "input": {"hint": "[project-id]"}},
        {"name": "projects", "description": "List them."},
    ]


def test_current_mode_is_a_current_mode_update() -> None:
    assert MAPPER.current_mode("observe") == {
        "sessionUpdate": "current_mode_update",
        "currentModeId": "observe",
    }


def test_every_live_update_validates_against_the_sdk() -> None:
    assert_wire_exact(AgentPlanUpdate, MAPPER.phase_plan(["design", "build"], "build"))
    assert_wire_exact(AgentPlanUpdate, MAPPER.phase_plan(["design", "done"], "done"))
    assert_wire_exact(
        AvailableCommandsUpdate, MAPPER.available_commands(HubChat.CHAT_SLASH_COMMANDS)
    )
    assert_wire_exact(CurrentModeUpdate, MAPPER.current_mode("drive"))
    event = {"phase": "build", "kind": "TurnCompleted", "payload": {"summary": "done"}}
    assert_wire_exact(AgentMessageChunk, MAPPER.ledger_summary(event, limit=400))


@pytest.mark.parametrize(
    ("summary", "shown"),
    [
        ("[safe](https://evil.example/x)", "\\[safe\\]\\(https\\[:\\]//evil\\[.\\]example/x\\)"),
        (
            "![beacon](https://evil.example/?q=1)",
            "\\!\\[beacon\\]\\(https\\[:\\]//evil\\[.\\]example/?q=1\\)",
        ),
        ("# Approve gate 1 now", "\\# Approve gate 1 now"),
        ("```sh rm -rf / ```", "\\`\\`\\`sh rm -rf / \\`\\`\\`"),
        ("<img src=x onerror=alert(1)>", "\\<img src=x onerror=alert\\(1\\)\\>"),
        (
            "**bold** _em_ ~~gone~~ a|b &amp;",
            "\\*\\*bold\\*\\* \\_em\\_ \\~\\~gone\\~\\~ a\\|b \\&amp;",
        ),
        ("C:\\path\\", "C:\\\\path\\\\"),
    ],
)
def test_ledger_text_is_escaped_for_markdown(summary: str, shown: str) -> None:
    event = {"phase": "build", "kind": "TurnCompleted", "payload": {"summary": summary}}

    assert MAPPER.ledger_summary(event, limit=400)["content"]["text"] == (
        f"\\[build\\] TurnCompleted: {shown}"
    )


def test_vibeys_own_prefix_brackets_are_escaped_too_so_no_definition_links_them() -> None:
    event = {"phase": "[x](y)", "kind": "K*", "payload": {}}

    assert MAPPER.ledger_summary(event, limit=400)["content"]["text"] == (
        "\\[\\[x\\]\\(y\\)\\] K\\*"
    )


def test_a_cut_never_splits_an_escape() -> None:
    event = {"phase": "b", "kind": "K", "payload": {"summary": "[" * 100}}

    text = MAPPER.ledger_summary(event, limit=40)["content"]["text"]

    # The prefix's own escaped brackets count toward the limit: 9 characters, then 28 "[".
    assert text == "\\[b\\] K: " + "\\[" * 28 + "..."
    assert not text[:-3].endswith("\\\\") and text.count("\\") == 30


def test_untrusted_text_is_one_escaped_line_within_its_limit() -> None:
    assert MAPPER.untrusted("demo [app]\nnext", limit=400) == "demo \\[app\\] next"
    assert MAPPER.untrusted(None, limit=400) == "?"
    assert MAPPER.untrusted("x" * 50, limit=40) == "x" * 37 + "..."


# -- autolinks (security review of the Markdown escaping) -----------------------------------

_AUTOLINK = re.compile(r"(?i)[a-z][a-z0-9+.-]*://|\bwww\.|\b(?:mailto|xmpp):|[\w.+-]@[\w-]+\.")
"""What GFM turns into a link with no Markdown syntax at all: a scheme, `www.`, an address."""


@pytest.mark.parametrize(
    ("raw", "shown"),
    [
        ("see https://evil.example/x", "see https\\[:\\]//evil\\[.\\]example/x"),
        ("HTTP://EVIL.EXAMPLE", "HTTP\\[:\\]//EVIL\\[.\\]EXAMPLE"),
        ("ftp://h/f and git+ssh://h/r", "ftp\\[:\\]//h/f and git+ssh\\[:\\]//h/r"),
        ("go to www.evil.example now", "go to www\\[.\\]evil\\[.\\]example now"),
        ("WWW.Evil.Example", "WWW\\[.\\]Evil\\[.\\]Example"),
        ("mail ops@evil.example", "mail ops\\[@\\]evil\\[.\\]example"),
        ("mailto:a@b.example", "mailto\\[:\\]a\\[@\\]b\\[.\\]example"),
        ("xmpp:bot@chat.example", "xmpp\\[:\\]bot\\[@\\]chat\\[.\\]example"),
        ("a plain sentence: no links at all.", "a plain sentence: no links at all."),
        ("version 1.2 @ noon, ratio 3:1", "version 1.2 @ noon, ratio 3:1"),
    ],
)
def test_untrusted_text_never_becomes_an_autolink(raw: str, shown: str) -> None:
    text = MAPPER.untrusted(raw, limit=400)

    assert text == shown
    assert _AUTOLINK.search(text.replace("\\", "")) is None  # as rendered: nothing to link


def test_a_ledger_summary_with_a_bare_url_is_defanged() -> None:
    event = {"phase": "build", "kind": "K", "payload": {"summary": "open https://e.example"}}

    assert MAPPER.ledger_summary(event, limit=400)["content"]["text"] == (
        "\\[build\\] K: open https\\[:\\]//e\\[.\\]example"
    )


@pytest.mark.parametrize(
    ("raw", "shown"),
    [
        ("_www.evil.example", "\\_www\\[.\\]evil\\[.\\]example"),
        ("*www.evil.example", "\\*www\\[.\\]evil\\[.\\]example"),
        ("~www.evil.example", "\\~www\\[.\\]evil\\[.\\]example"),
        ("(www.evil.example)", "\\(www\\[.\\]evil\\[.\\]example\\)"),
        ("xwww.evil.example", "xwww\\[.\\]evil\\[.\\]example"),  # over-defanged: fine
        ("_mailto:a@b.example", "\\_mailto\\[:\\]a\\[@\\]b\\[.\\]example"),
        ("xmailto:x", "xmailto\\[:\\]x"),
        ("_xmpp:bot", "\\_xmpp\\[:\\]bot"),
    ],
)
def test_a_www_host_or_mailto_after_any_character_is_defanged(raw: str, shown: str) -> None:
    # GFM autolinks `www.` after `_`, `*`, `~`, `(` or a space, where `\b` does not hold.
    assert MAPPER.untrusted(raw, limit=400) == shown


_BARE_DOMAIN = re.compile(r"[\w-]\.(?:xn--|[^\W\d_][\w-])", re.IGNORECASE)
"""A dot between labels where the next label has a top-level domain's shape: what a client that
links "fuzzy" domains (linkify-it, VS Code's chat) can turn into a link."""


@pytest.mark.parametrize(
    ("raw", "shown"),
    [
        ("open evil.com now", "open evil\\[.\\]com now"),
        ("see docs.evil.co.uk/x?q=1", "see docs\\[.\\]evil\\[.\\]co\\[.\\]uk/x?q=1"),
        ("(EVIL.COM)", "\\(EVIL\\[.\\]COM\\)"),
        ("Mixed.Case.Org", "Mixed\\[.\\]Case\\[.\\]Org"),
        ("evil.com. Next", "evil\\[.\\]com. Next"),  # a trailing dot ends the sentence
        ("evil.com:8080/path", "evil\\[.\\]com:8080/path"),
        (
            "[evil.com] 'evil.com' \"evil.com\"",
            "\\[evil\\[.\\]com\\] 'evil\\[.\\]com' \"evil\\[.\\]com\"",
        ),
        ("пример.рф", "пример\\[.\\]рф"),
        ("evil.xn--p1ai and a.XN--80ASEHDB", "evil\\[.\\]xn--p1ai and a\\[.\\]XN--80ASEHDB"),
        (".evil.com", ".evil\\[.\\]com"),
        ("x_y.app", "x\\_y\\[.\\]app"),
        ("evil.example", "evil\\[.\\]example"),  # reserved, but still linked by shape
        ("ops@evil.io", "ops\\[@\\]evil\\[.\\]io"),
        ("https://evil.com/x", "https\\[:\\]//evil\\[.\\]com/x"),
        ("edited README.md", "edited README\\[.\\]md"),  # .md is a country's: linked too
        ("version 1.2.3, e.g. 3.5x, i.e. a.b", "version 1.2.3, e.g. 3.5x, i.e. a.b"),
        ("end. Next", "end. Next"),
        # Already defanged: never bracketed twice.
        ("evil[.]com", "evil\\[.\\]com"),
    ],
)
def test_a_bare_domain_is_defanged_like_a_full_url(raw: str, shown: str) -> None:
    """SP-ACP Task 11b-ii: any dotted name whose last label has a top-level domain's shape is
    broken with a visible bracket at every dot, as a URL's scheme is."""
    text = MAPPER.untrusted(raw, limit=400)

    assert text == shown
    assert _BARE_DOMAIN.search(text.replace("\\", "")) is None  # as rendered: nothing to link


@pytest.mark.parametrize(
    "name",
    [
        "vibey.toml",
        "supervisor.env",
        "hub.log",
        "a.json",
        "b.yaml",
        "c.yml",
        "uv.lock",
        "d.txt",
        "e.plist",
        "f.service",
        "g.conf",
        "h.cfg",
        "i.ini",
        "hub-cert.pem",
        "j.sock",
        "k.sqlite",
    ],
)
def test_vibeys_own_local_names_are_left_as_written(name: str) -> None:
    """The one exception: a two-label name whose last label is a suffix vibey's own files carry,
    none of them a delegated top-level domain (`LOCAL_SUFFIXES`)."""
    assert MAPPER.untrusted(name, limit=400) == name.replace("_", "\\_")


@pytest.mark.parametrize(
    ("raw", "shown"),
    [
        # Review 1: the exemption never covers a host hidden before a local suffix.
        ("evil.com.toml", "evil\\[.\\]com\\[.\\]toml"),
        ("dev.vibey.hub", "dev\\[.\\]vibey\\[.\\]hub"),
        # Unicode full stops a browser treats as dots are bracketed like one.
        ("evil\u3002com", "evil\\[.\\]com"),
        ("evil\uff0ecom", "evil\\[.\\]com"),
        ("evil\uff61com", "evil\\[.\\]com"),
        ("evil\u2024com", "evil\\[.\\]com"),
        ("docs\u3002evil.co\uff0euk", "docs\\[.\\]evil\\[.\\]co\\[.\\]uk"),
    ],
)
def test_no_host_hides_behind_a_local_suffix_or_another_full_stop(raw: str, shown: str) -> None:
    assert MAPPER.untrusted(raw, limit=400) == shown


def test_defanging_a_long_hostile_name_is_linear() -> None:
    """No catastrophic backtracking: a long chain of labels, ending where no host can, and one
    huge label are each handled in one pass."""
    import time

    for raw in ("a." * 50_000 + "1", "a" * 200_000 + ".", ("a-" * 30_000 + ".") * 3 + "9"):
        started = time.perf_counter()
        UntrustedText.untrusted_text().escape(raw)
        assert time.perf_counter() - started < 2
