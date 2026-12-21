# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The one actor-label policy `vibey budget --by` and `vibey answer --by` share."""

import pytest

from vibey.domain.engine.models.invalid_actor_label import InvalidActorLabel
from vibey.domain.engine.models.invalid_budget_change import InvalidBudgetChange
from vibey.domain.engine.services.actor_label_policy import ActorLabelPolicy
from vibey.domain.engine.services.interfaces.actor_label_policy_interface import (
    ActorLabelPolicyInterface,
)


def test_the_policy_satisfies_its_interface() -> None:
    assert isinstance(ActorLabelPolicy.actor_labels(), ActorLabelPolicyInterface)


def test_no_label_is_the_account_and_a_label_is_stripped() -> None:
    assert ActorLabelPolicy.actor_labels().resolve(None, account="adam") == "adam"
    assert (
        ActorLabelPolicy.actor_labels().resolve("  vibey-vscode ", account="adam") == "vibey-vscode"
    )
    longest = "x" * ActorLabelPolicy.MAX_LENGTH
    assert ActorLabelPolicy.actor_labels().resolve(longest, account="adam") == longest


@pytest.mark.parametrize(
    ("label", "why"),
    [
        ("   ", "cannot be empty"),
        ("x" * (ActorLabelPolicy.MAX_LENGTH + 1), "is over 200 characters"),
        ("adam\nforged line", "cannot contain control or formatting"),
        ("adam‮gnissim", "cannot contain control or formatting"),
    ],
)
def test_a_label_that_cannot_be_recorded_is_refused(label: str, why: str) -> None:
    with pytest.raises(InvalidActorLabel, match=f"the name a record is made under {why}"):
        ActorLabelPolicy.actor_labels().resolve(label, account="adam")


def test_a_command_refuses_in_its_own_words() -> None:
    budget = ActorLabelPolicy(
        subject="the name a change is recorded under", error=InvalidBudgetChange
    )
    with pytest.raises(InvalidBudgetChange, match="the name a change is recorded under cannot"):
        budget.resolve("", account="adam")
