# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The hub's scope policy: deny by default, one scope per action, and nothing reserved."""

import itertools

import pytest

from vibey.domain.hub_scope import (
    AGENT_DEFAULT_SCOPES,
    HUB_SCOPES,
    NEVER_FROM_THE_HUB,
    REQUIRED_SCOPE,
    HubAction,
    HubForbidden,
    HubScope,
)
from vibey.domain.interfaces.hub_scope_interface import HubScopePolicyInterface


def test_the_policy_meets_its_seam_and_every_action_needs_a_scope() -> None:
    assert isinstance(HUB_SCOPES, HubScopePolicyInterface)
    assert set(REQUIRED_SCOPE) == set(HubAction)
    assert isinstance(HubForbidden("x"), Exception)


def test_the_full_matrix_permits_exactly_the_required_scope() -> None:
    for size in range(len(HubScope) + 1):
        for subset in itertools.combinations(HubScope, size):
            granted = frozenset(subset)
            for action in HubAction:
                assert HUB_SCOPES.permits(granted, action) == (REQUIRED_SCOPE[action] in granted)


def test_the_web_scope_alone_covers_search_and_fetch_and_is_the_agents_by_default() -> None:
    """A query and a URL leave the computer (ADR-0102), so neither is a read: `view` reaches
    neither, `web` reaches both, and the agent holds `web` unless `[hub] agent_scopes` drops it."""
    web = frozenset({HubScope.WEB})
    for action in (HubAction.WEB_SEARCH, HubAction.WEB_FETCH):
        assert REQUIRED_SCOPE[action] is HubScope.WEB
        assert HUB_SCOPES.permits(web, action)
        assert not HUB_SCOPES.permits(frozenset(HubScope) - web, action)
    assert {a for a in HubAction if HUB_SCOPES.permits(web, a)} == {
        HubAction.WEB_SEARCH,
        HubAction.WEB_FETCH,
    }
    assert HubScope.WEB in AGENT_DEFAULT_SCOPES
    assert HubScope.WEB.value == "web"


def test_view_cannot_answer_and_answer_cannot_spend() -> None:
    assert not HUB_SCOPES.permits(frozenset({HubScope.VIEW}), HubAction.ANSWER_GATE)
    assert not HUB_SCOPES.permits(frozenset({HubScope.ANSWER}), HubAction.ANSWER_SPEND_GATE)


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
    assert HUB_SCOPES.action_for_gate(kind) is action


@pytest.mark.parametrize(
    ("kind", "options", "spends"),
    [
        ("choice", ("local_only", "deploy"), True),
        ("choice", ("deploy", "local_only"), True),
        ("approval", ("local_only", "deploy"), True),
        ("choice", ("yes", "no"), False),
        ("choice", ("local_only",), False),
        ("choice", (), False),
        ("budget_exhausted", (), True),
    ],
)
def test_the_deployment_opt_in_is_a_spend_gate_by_its_options(
    kind: str, options: tuple[str, ...], spends: bool
) -> None:
    """ADR-0067's gap: the opt-in is a plain `choice` gate, told apart by its options."""
    assert HUB_SCOPES.is_spend_gate(kind, options) is spends
    expected = HubAction.ANSWER_SPEND_GATE if spends else HubAction.ANSWER_GATE
    assert HUB_SCOPES.action_for_gate(kind, options) is expected


@pytest.mark.parametrize(
    ("answer", "action"),
    [
        ({"choice": "local_only"}, HubAction.ANSWER_GATE),
        ({"choice": "deploy"}, HubAction.ANSWER_SPEND_GATE),
        ({}, HubAction.ANSWER_SPEND_GATE),
        (None, HubAction.ANSWER_SPEND_GATE),
    ],
)
def test_declining_the_deployment_opt_in_is_not_a_spend(
    answer: dict[str, object] | None, action: HubAction
) -> None:
    assert HUB_SCOPES.action_for_gate("choice", ("local_only", "deploy"), answer) is action


def test_declining_does_not_unlock_any_other_spend_gate() -> None:
    declined = {"choice": "local_only"}
    assert (
        HUB_SCOPES.action_for_gate("budget_exhausted", (), declined) is HubAction.ANSWER_SPEND_GATE
    )
    assert HUB_SCOPES.action_for_gate("choice", ("yes", "no"), declined) is HubAction.ANSWER_GATE


def test_no_scope_and_no_action_can_reach_what_is_reserved() -> None:
    for name in NEVER_FROM_THE_HUB:
        assert HUB_SCOPES.reserved(name)
        assert name not in {a.value for a in HubAction} | {s.value for s in HubScope}
    assert not HUB_SCOPES.reserved("read")


def test_a_grant_naming_an_unknown_scope_is_refused() -> None:
    assert HUB_SCOPES.parse(frozenset({"view", "bump"})) == {HubScope.VIEW, HubScope.BUMP}
    with pytest.raises(ValueError):
        HUB_SCOPES.parse(frozenset({"admin"}))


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
    assert HUB_SCOPES.reserved_command(argv) == capability
    if capability is not None:
        assert HUB_SCOPES.reserved(capability)


def test_running_on_the_workflows_needs_its_own_scope() -> None:
    assert HUB_SCOPES.permits(frozenset({HubScope.WORKFLOWS}), HubAction.RUN_ON_WORKFLOWS)
    assert not HUB_SCOPES.permits(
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
    assert {s.value for s in HUB_SCOPES.scopes_for_command(argv)} == needs


def test_the_command_words_skip_global_options_and_stop_at_the_first_option() -> None:
    assert HUB_SCOPES.command_words(("--log-file", "f", "-v", "queue", "bump", "--x", "y")) == (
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
    assert HUB_SCOPES.scopes_for_command(argv) == frozenset(HubScope)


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
    assert HUB_SCOPES.scopes_for_command(argv) == frozenset({HubScope.WORKFLOWS, HubScope.VIEW})
