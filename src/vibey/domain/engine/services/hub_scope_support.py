# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import functools
from typing import TYPE_CHECKING, Final

from vibey.domain.engine.models.hub_action import HubAction
from vibey.domain.engine.models.hub_scope import HubScope
from vibey.domain.engine.services.interfaces.hub_scope_support_interface import (
    HubScopeSupportInterface,
)

if TYPE_CHECKING:
    from vibey.domain.engine.services.hub_scope_policy import HubScopePolicy


class HubScopeSupport(HubScopeSupportInterface):
    """What a caller of the hub may do: scopes, the actions they cover, and the ones none does.

    The hub (`vibey serve`, ADR-0067) answers every hub client over HTTP. Each request is
    one `HubAction`, and each action needs exactly one `HubScope`. A caller holds a set of
    scopes; an action is permitted only when the set holds the scope it needs. The default is
    the empty set, so a caller nobody granted anything is refused everything (deny by default,
    sub-doctrines 10.c and 12.j).

    Some things are never a hub action at all, whatever a caller holds: declaring paid use,
    lifting a cap or changing one, the database DSN, migrations and the canon. They belong to
    the host's own configuration and to the operator's merge, and a device that could reach
    them would make the host's declarations mean nothing. `NEVER_FROM_THE_HUB` names them, and
    `HubScopePolicy.reserved` reports whether a named capability is one of them, so an adapter
    that is asked for one refuses it by the same list the tests read.

    Pure: no I/O, no clock.
    """

    @classmethod
    @functools.cache
    def required_scope(cls) -> dict[HubAction, HubScope]:
        return {
            HubAction.READ: HubScope.VIEW,
            HubAction.ANSWER_GATE: HubScope.ANSWER,
            HubAction.ANSWER_SPEND_GATE: HubScope.SPEND,
            HubAction.RUN_WORK: HubScope.RUN,
            HubAction.BUMP_JOB: HubScope.BUMP,
            HubAction.RUN_ON_WORKFLOWS: HubScope.WORKFLOWS,
            HubAction.READ_ACP_SESSIONS: HubScope.VIEW,
            HubAction.RECORD_ACP_SESSION: HubScope.ACP_SESSIONS,
            HubAction.WEB_SEARCH: HubScope.WEB,
            HubAction.WEB_FETCH: HubScope.WEB,
        }

    """The one scope each action needs. Total over `HubAction`; a test holds it so."""

    AGENT_PRINCIPAL: Final = "agent"

    """The name the hub knows a host LLM's MCP server by (ADR-0100): what it is recorded and budgeted
under, and whose hourly `[web]` budget every engine session's web call also draws on (SP-LOOPS
Phase 6, R2)."""

    AGENT_DEFAULT_SCOPES: Final[frozenset[HubScope]] = frozenset(
        {HubScope.VIEW, HubScope.ANSWER, HubScope.RUN, HubScope.ACP_SESSIONS, HubScope.WEB}
    )

    """What a host LLM driving vibey through MCP (ADR-0100) or an editor over ACP may do unless
`[hub] agent_scopes` says otherwise: look, answer a gate that does not spend, start, pause or
unwind work, keep its own ACP sessions' logs, and search the web and read a public page through
the hub (`web`, bounded by `[web]`'s budgets and recorded on the ledger). Never `spend`, `bump` or `workflows`: a model
that has been argued out of its instructions must not be able to spend money by answering a
budget gate, so the hub itself refuses it. A paired device gets only what the host offers it,
so neither `acp_sessions` nor `web` is ever a device's by default."""

    NEVER_FROM_THE_HUB: Final[frozenset[str]] = frozenset(
        {
            "declare_paid_use",
            "no_cap",
            "change_caps",
            "database_dsn",
            "migrations",
            "canon",
            "state_sync",
        }
    )

    """Capabilities no scope grants and no hub route offers. They stay on the host."""

    RESERVED_COMMANDS: Final[dict[tuple[str, ...], str]] = {
        ("migrate",): "migrations",
        ("budget", "set"): "change_caps",
        ("budget", "clear"): "change_caps",
        ("budget", "cap"): "change_caps",
        ("budget", "no-cap"): "no_cap",
        ("state",): "state_sync",
    }

    """The vibey commands that reach a `NEVER_FROM_THE_HUB` capability, by their leading words.
A command sent to the workflows through the hub (ADR-0085) runs where a repository may have
declared its real database, so the hub refuses these there exactly as it never routes them
itself. Paid use, the DSN and the canon have no command: they are declared in files."""

    READ_COMMANDS: Final[dict[tuple[str, ...], frozenset[str]]] = {
        (): frozenset(),  # global options alone: --version, --help
        ("status",): frozenset({"--json"}),
        ("projects",): frozenset({"--json"}),
        ("gates",): frozenset({"--json"}),  # not --remind: it notifies
        ("engines",): frozenset(),
        ("loops",): frozenset({"--json"}),
        ("cost",): frozenset(),
        # Not --record, --fit-output, --install-postgres, --conformance or --sovereign-fit:
        # they write, install, or run an engine.
        ("doctor",): frozenset({"--project", "--engines", "--provider", "--engine", "--cluster"}),
        ("ledger", "show"): frozenset({"--kind", "--limit", "--phase", "-n"}),
        ("ledger", "search"): frozenset(
            {
                "--actor",
                "--digest",
                "--id",
                "--json",
                "--kind",
                "--limit",
                "--since",
                "--text",
                "--until",
                "-n",
            }
        ),
        ("queue", "list"): frozenset({"--json"}),
        ("budget", "show"): frozenset({"--all", "--json"}),
        ("ultra", "status"): frozenset({"--json"}),
        ("deploy", "status"): frozenset(),
        ("deploy", "inspect"): frozenset(),
    }

    """The vibey commands that only read, each with the options that keep it a read. A read
command that carries any other option -- `gates --remind`, `doctor --record` -- is not
taken for a read: it needs every scope, so an option added to a command later fails closed."""

    @classmethod
    @functools.cache
    def command_actions(cls) -> dict[tuple[str, ...], frozenset[HubAction]]:
        return {
            **{words: frozenset({HubAction.READ}) for words in HubScopeSupport.READ_COMMANDS},
            # The command line cannot say whether the gate spends money, so both are needed.
            ("answer",): frozenset({HubAction.ANSWER_GATE, HubAction.ANSWER_SPEND_GATE}),
            ("queue", "bump"): frozenset({HubAction.BUMP_JOB}),
            ("queue", "unbump"): frozenset({HubAction.BUMP_JOB}),
            ("work",): frozenset({HubAction.RUN_WORK}),
            ("worker",): frozenset({HubAction.RUN_WORK}),
            ("ultra", "start"): frozenset({HubAction.RUN_WORK}),
            ("ultra", "stop"): frozenset({HubAction.RUN_WORK}),
            ("abandon",): frozenset({HubAction.RUN_WORK}),
        }

    """What a vibey command sent to the workflows through the hub does, as hub actions. On a
repository that declares its real database the command acts on it, so the `workflows` scope
alone must not let a device do what its other scopes do not: the caller needs the scope of
each action too, and a command not named here needs every scope the hub defines (ADR-0085)."""

    SPEND_GATE_KINDS: Final[frozenset[str]] = frozenset(
        {
            "budget_exhausted",
            "deploy_interview",
            "deploy_acceptance",
            "deploy_cancel_unreleased",
            "deploy_demo_review",
            "deploy_rollback_needs_consent",
            "deploy_rollback_no_target",
            "deploy_failure_triage",
        }
    )

    """Gate kinds whose answer decides whether money is spent -- resuming past a cap, or a
deployment stage that provisions cloud resources: answering one needs `spend`, and
`answer` alone is not enough. The REVIEW phase's opt-in to deployment is a generic
`choice` gate and cannot be told apart by kind; `HubScopePolicy.action_for_gate` tells it apart
by its options (`DEPLOYMENT_OPT_IN_OPTIONS`, below), closing the gap ADR-0067 recorded."""

    DEPLOYMENT_OPT_IN_PROMPT: Final = "Review accepted. Deploy to target infrastructure?"

    DEPLOYMENT_OPT_IN_OPTIONS: Final[tuple[str, str]] = ("local_only", "deploy")

    """The REVIEW phase's deployment opt-in, as `review.deployment_choice` raises it: a `choice`
gate with these options, `local_only` first and its default. Its kind cannot tell it apart
(the ADR-0067 gap above), so a surface that must not answer it -- an editor over ACP, where a
click would opt a project into provisioning real infrastructure -- recognises it by these
options; the handler raises it from these constants, so the two cannot drift apart."""

    @classmethod
    @functools.cache
    def hub_scopes(cls) -> HubScopePolicy:
        from vibey.domain.engine.services.hub_scope_policy import HubScopePolicy

        return HubScopePolicy()

    """The policy every hub adapter consults. Stateless, so one instance serves."""
