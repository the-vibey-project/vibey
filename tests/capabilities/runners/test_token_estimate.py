# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The one token estimate a loop's capability budgets are measured in: characters over four,
rounded up (SP-LOOPS Phase 5, R8)."""

from __future__ import annotations

from hypothesis import given
from hypothesis import strategies as st

from vibey.capabilities.runners.services.interfaces.token_estimate_interface import (
    TokenEstimateInterface,
)
from vibey.capabilities.runners.services.token_estimate import TokenEstimate


def test_an_estimate_rounds_up_and_empty_text_costs_nothing() -> None:
    assert isinstance(TokenEstimate.token_estimate(), TokenEstimateInterface)
    assert isinstance(TokenEstimate(), TokenEstimateInterface)
    assert TokenEstimate.CHARS_PER_TOKEN == 4
    assert TokenEstimate.token_estimate().tokens("") == 0
    assert TokenEstimate.token_estimate().tokens("a") == 1
    assert TokenEstimate.token_estimate().tokens("abcd") == 1
    assert TokenEstimate.token_estimate().tokens("abcde") == 2
    assert TokenEstimate.token_estimate().chars(0) == 0
    assert TokenEstimate.token_estimate().chars(3072) == 12288


@given(text=st.text(max_size=200))
def test_text_within_a_budget_of_chars_never_costs_more_than_its_tokens(text: str) -> None:
    """`chars` and `tokens` agree: text no longer than `chars(n)` costs at most `n`."""
    cost = TokenEstimate.token_estimate().tokens(text)
    assert (
        len(text)
        <= TokenEstimate.token_estimate().chars(cost)
        < len(text) + TokenEstimate.CHARS_PER_TOKEN
    )
