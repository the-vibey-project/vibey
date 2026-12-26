# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The one interaction contract every chat surface asks (#1510, part of #85)."""

from __future__ import annotations

from pathlib import Path

from tests.fakes.interaction import InMemoryInteractionPolicy
from vibey.infrastructure.gh.models.conversation_config import ConversationConfig
from vibey.infrastructure.gh.models.gh_config import GhConfig
from vibey.infrastructure.gh.services.conversation import Conversation
from vibey.infrastructure.gh.services.interaction_policy import InteractionPolicy
from vibey.infrastructure.gh.services.interfaces.interaction_policy_interface import (
    InteractionPolicyInterface,
)

ROOT = Path(".")


def _policy(**overrides: object) -> InteractionPolicy:
    values: dict[str, object] = {
        "ignore_actors": ("vibey[bot]",),
        "trusted": ("maintainer",),
        "respond_to_untrusted": False,
        "max_interactions": 2,
    }
    values.update(overrides)
    return InteractionPolicy(**values)  # type: ignore[arg-type]


def test_both_spellings_of_an_own_identity_are_the_automation() -> None:
    policy = _policy()

    assert policy.is_own("vibey[bot]")
    assert policy.is_own("app/vibey")
    assert not policy.is_own("maintainer")


def test_trust_is_the_named_set_and_an_empty_login_is_never_trusted() -> None:
    policy = _policy(trusted=("maintainer", ""))

    assert policy.is_trusted("maintainer")
    assert not policy.is_trusted("stranger")
    assert not policy.is_trusted("")


def test_a_stranger_is_answered_only_when_the_repository_opts_in() -> None:
    assert _policy().may_respond("maintainer")
    assert not _policy().may_respond("stranger")
    assert _policy(respond_to_untrusted=True).may_respond("stranger")


def test_the_budget_ends_at_the_maximum() -> None:
    assert _policy().within_budget(1)
    assert not _policy().within_budget(2)


def test_text_is_data_one_bounded_line() -> None:
    assert _policy().as_data("a\nb\x00c", limit=4) == "a b"
    assert len(_policy().as_data("x" * 500)) == 300


def test_from_config_reads_the_conversation_table_the_owner_and_the_trusted_authors() -> None:
    cfg = GhConfig(
        root=ROOT,
        owner="boss",
        trusted_authors=("maintainer",),
        conversation=ConversationConfig(
            ignore_actors=("me[bot]",), max_interactions=1, respond_to_untrusted=True
        ),
    )

    policy = InteractionPolicy.from_config(cfg)

    assert policy.is_own("app/me")
    assert policy.is_trusted("boss") and policy.is_trusted("maintainer")
    assert policy.may_respond("stranger")
    assert policy.within_budget(0) and not policy.within_budget(1)


def test_from_config_without_an_owner_trusts_no_empty_login() -> None:
    assert not InteractionPolicy.from_config(GhConfig(root=ROOT, owner="")).is_trusted("")


def test_the_real_policy_and_the_fake_satisfy_the_interface() -> None:
    assert isinstance(_policy(), InteractionPolicyInterface)
    assert isinstance(InMemoryInteractionPolicy(), InteractionPolicyInterface)


def test_evaluate_asks_the_injected_policy_and_the_loop_guard_comes_first() -> None:
    fake = InMemoryInteractionPolicy(own=frozenset({"someone"}))
    comment = {"id": 1, "author": {"login": "someone"}, "body": "@vibey hello"}

    outcome = Conversation.evaluate(
        comment, {"number": 7, "state": "OPEN"}, GhConfig(root=ROOT), interaction=fake
    )

    assert outcome.state == Conversation.SKIP
    assert outcome.reason == "the automation does not answer its own comments"
    assert ("is_own", "someone") in fake.asked


def test_evaluate_takes_stranger_and_budget_answers_from_the_policy() -> None:
    comment = {"id": 1, "author": {"login": "someone"}, "body": "@vibey hello"}
    subject = {"number": 7, "state": "OPEN"}

    stranger = Conversation.evaluate(
        comment, subject, GhConfig(root=ROOT), interaction=InMemoryInteractionPolicy()
    )
    spent = Conversation.evaluate(
        comment,
        subject,
        GhConfig(root=ROOT),
        interaction=InMemoryInteractionPolicy(trusted=frozenset({"someone"}), budget=0),
    )

    assert stranger.state == Conversation.SKIP and not stranger.trusted
    assert spent.state == Conversation.BLOCKED and spent.trusted
