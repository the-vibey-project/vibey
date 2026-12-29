# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The hub's scope policy: deny by default, one scope per action, and nothing reserved."""

import itertools
import json
from pathlib import Path

import pytest

from vibey.domain.engine.models.hub_action import HubAction
from vibey.domain.engine.models.hub_forbidden import HubForbidden
from vibey.domain.engine.models.hub_scope import HubScope
from vibey.domain.engine.services.hub_scope_support import HubScopeSupport
from vibey.domain.engine.services.interfaces.hub_scope_policy_interface import (
    HubScopePolicyInterface,
)


def test_the_policy_meets_its_seam_and_every_action_needs_a_scope() -> None:
    assert isinstance(HubScopeSupport.hub_scopes(), HubScopePolicyInterface)
    assert set(HubScopeSupport.required_scope()) == set(HubAction)
    assert isinstance(HubForbidden("x"), Exception)


def test_the_full_matrix_permits_exactly_the_required_scope() -> None:
    for size in range(len(HubScope) + 1):
        for subset in itertools.combinations(HubScope, size):
            granted = frozenset(subset)
            for action in HubAction:
                assert HubScopeSupport.hub_scopes().permits(granted, action) == (
                    HubScopeSupport.required_scope()[action] in granted
                )


def test_the_web_scope_alone_covers_search_and_fetch_and_is_the_agents_by_default() -> None:
    """A query and a URL leave the computer (ADR-0102), so neither is a read: `view` reaches
    neither, `web` reaches both, and the agent holds `web` unless `[hub] agent_scopes` drops it."""
    web = frozenset({HubScope.WEB})
    for action in (HubAction.WEB_SEARCH, HubAction.WEB_FETCH):
        assert HubScopeSupport.required_scope()[action] is HubScope.WEB
        assert HubScopeSupport.hub_scopes().permits(web, action)
        assert not HubScopeSupport.hub_scopes().permits(frozenset(HubScope) - web, action)
    assert {a for a in HubAction if HubScopeSupport.hub_scopes().permits(web, a)} == {
        HubAction.WEB_SEARCH,
        HubAction.WEB_FETCH,
    }
    assert HubScope.WEB in HubScopeSupport.AGENT_DEFAULT_SCOPES
    assert HubScope.WEB.value == "web"


def test_view_cannot_answer_and_answer_cannot_spend() -> None:
    assert not HubScopeSupport.hub_scopes().permits(
        frozenset({HubScope.VIEW}), HubAction.ANSWER_GATE
    )
    assert not HubScopeSupport.hub_scopes().permits(
        frozenset({HubScope.ANSWER}), HubAction.ANSWER_SPEND_GATE
    )


@pytest.mark.parametrize(
    ("kind", "action"),
    [
        ("budget_exhausted", HubAction.ANSWER_SPEND_GATE),
        ("deploy_acceptance", HubAction.ANSWER_SPEND_GATE),
        ("approval", HubAction.ANSWER_GATE),
        ("choice", HubAction.ANSWER_GATE),
    ],
)
def test_a_gates_kind_decides_whether_answering_spends(kind: str, action: HubAction) -> None:
    assert HubScopeSupport.hub_scopes().action_for_gate(kind) is action


def test_the_deployment_opt_in_spends_whatever_its_kind_because_its_options_say_so() -> None:
    assert HubScopeSupport.hub_scopes().action_for_gate(
        "choice", HubScopeSupport.DEPLOYMENT_OPT_IN_OPTIONS
    ) is (HubAction.ANSWER_SPEND_GATE)
    assert HubScopeSupport.hub_scopes().action_for_gate("choice", ("deploy", "local_only")) is (
        HubAction.ANSWER_SPEND_GATE
    )
    assert (
        HubScopeSupport.hub_scopes().action_for_gate("choice", ("yes", "no"))
        is HubAction.ANSWER_GATE
    )
    assert HubScopeSupport.hub_scopes().action_for_gate("choice", ()) is HubAction.ANSWER_GATE


def test_the_rule_the_clients_copy_is_the_rule_the_hub_applies() -> None:
    """The npm and Rust clients test their own copy of this rule against the same file."""
    cases = json.loads(
        (Path(__file__).parents[2] / "clients/shared/cases/spending-gates.json").read_text("utf-8")
    )
    assert cases
    for case in cases:
        action = HubScopeSupport.hub_scopes().action_for_gate(case["kind"], tuple(case["options"]))
        assert (action is HubAction.ANSWER_SPEND_GATE) is case["spends"], case


def test_no_scope_and_no_action_can_reach_what_is_reserved() -> None:
    for name in HubScopeSupport.NEVER_FROM_THE_HUB:
        assert HubScopeSupport.hub_scopes().reserved(name)
        assert name not in {a.value for a in HubAction} | {s.value for s in HubScope}
    assert not HubScopeSupport.hub_scopes().reserved("read")


def test_a_grant_naming_an_unknown_scope_is_refused() -> None:
    assert HubScopeSupport.hub_scopes().parse(frozenset({"view", "bump"})) == {
        HubScope.VIEW,
        HubScope.BUMP,
    }
    with pytest.raises(ValueError):
        HubScopeSupport.hub_scopes().parse(frozenset({"admin"}))


@pytest.mark.parametrize(
    ("argv", "capability"),
    [
        (("migrate",), "migrations"),
        (("budget", "no-cap"), "no_cap"),
        (("budget", "cap", "p"), "change_caps"),
        (("-v", "budget", "set", "p", "--usd", "5"), "change_caps"),
        (("--log-level", "DEBUG", "budget", "clear", "p"), "change_caps"),
        (("state", "sync", "--every", "300"), "state_sync"),
        (("-v", "state", "key", "--show"), "state_sync"),
        (("--log-file", "migrate", "status"), None),  # the option's value is no command
        (("budget", "show"), None),
        (("status", "--json"), None),
        (("queue", "bump", "migrate"), None),
        (("ledger", "--json", "migrate"), None),
        ((), None),
    ],
)
def test_a_command_line_names_the_reserved_capability_it_reaches(
    argv: tuple[str, ...], capability: str | None
) -> None:
    assert HubScopeSupport.hub_scopes().reserved_command(argv) == capability
    if capability is not None:
        assert HubScopeSupport.hub_scopes().reserved(capability)


def test_running_on_the_workflows_needs_its_own_scope() -> None:
    assert HubScopeSupport.hub_scopes().permits(
        frozenset({HubScope.WORKFLOWS}), HubAction.RUN_ON_WORKFLOWS
    )
    assert not HubScopeSupport.hub_scopes().permits(
        frozenset({HubScope.RUN, HubScope.VIEW}), HubAction.RUN_ON_WORKFLOWS
    )


@pytest.mark.parametrize(
    ("argv", "needs"),
    [
        (("status", "--json"), {"workflows", "view"}),
        (("--version",), {"workflows", "view"}),
        (("-v", "ledger", "search", "x"), {"workflows", "view"}),
        (("answer", "g", "--choice", "1"), {"workflows", "answer", "spend"}),
        (("queue", "bump", "j"), {"workflows", "bump"}),
        (("queue", "list"), {"workflows", "view"}),
        (("ultra", "start"), {"workflows", "run"}),
        (("new", "demo"), {s.value for s in HubScope}),
        (("ledger", "export"), {s.value for s in HubScope}),
        (("queue",), {s.value for s in HubScope}),
    ],
)
def test_a_command_sent_to_the_workflows_needs_the_scopes_of_what_it_does(
    argv: tuple[str, ...], needs: set[str]
) -> None:
    assert {s.value for s in HubScopeSupport.hub_scopes().scopes_for_command(argv)} == needs


def test_the_command_words_skip_global_options_and_stop_at_the_first_option() -> None:
    assert HubScopeSupport.hub_scopes().command_words(
        ("--log-file", "f", "-v", "queue", "bump", "--x", "y")
    ) == (
        "queue",
        "bump",
    )


@pytest.mark.parametrize(
    "argv",
    [
        ("gates", "--remind"),
        ("gates", "--remind", "--dry-run"),
        ("doctor", "--record"),
        ("doctor", "--install-postgres"),
        ("doctor", "--conformance"),
        ("doctor", "--fit-output=f.json"),
        ("ledger", "show", "-n5"),
        ("status", "--json", "--anything-new"),
        ("--log-file", "status", "status", "--remind"),
    ],
)
def test_a_read_command_carrying_an_option_that_is_not_a_read_needs_every_scope(
    argv: tuple[str, ...],
) -> None:
    """A read command is matched by its words, but one option can make it write or install:
    only its declared safe options keep it a read (security review of ADR-0085)."""
    assert HubScopeSupport.hub_scopes().scopes_for_command(argv) == frozenset(HubScope)


@pytest.mark.parametrize(
    "argv",
    [
        ("gates", "--json"),
        ("doctor", "--project", "p", "--engines"),
        ("ledger", "search", "--text=x", "-n", "5"),
        ("budget", "show", "--all", "--help"),
        ("-v", "--version"),
    ],
)
def test_a_read_command_with_only_its_safe_options_needs_view(argv: tuple[str, ...]) -> None:
    assert HubScopeSupport.hub_scopes().scopes_for_command(argv) == frozenset(
        {HubScope.WORKFLOWS, HubScope.VIEW}
    )
