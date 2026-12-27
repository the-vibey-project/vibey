# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Which ledger windows are due to be sealed (vibey#114)."""

import pytest
from hypothesis import given
from hypothesis import strategies as st

from vibey.domain.engine.services.interfaces.ledger_window_plan_interface import (
    LedgerWindowPlanInterface,
)
from vibey.domain.engine.services.ledger_window_plan import LedgerWindowPlan


def test_only_whole_windows_older_than_the_raw_tier_are_due() -> None:
    plan = LedgerWindowPlan(window=4)

    assert isinstance(plan, LedgerWindowPlanInterface)
    assert plan.due(0, standard_n=1) == ()
    assert plan.due(4, standard_n=1) == ()
    assert plan.due(5, standard_n=1) == ((1, 4),)
    assert plan.due(11, standard_n=3) == ((1, 4), (5, 8))


@given(st.integers(0, 500), st.integers(1, 50), st.integers(1, 50))
def test_due_windows_are_contiguous_from_one_and_never_reach_the_raw_tier(
    latest_seq: int, standard_n: int, window: int
) -> None:
    due = LedgerWindowPlan(window).due(latest_seq, standard_n=standard_n)

    sealed = [seq for first, last in due for seq in range(first, last + 1)]
    assert sealed == list(range(1, len(sealed) + 1))
    assert len(sealed) <= max(latest_seq - standard_n, 0) < len(sealed) + window


@pytest.mark.parametrize(("window", "standard_n"), [(0, 1), (1, 0)])
def test_an_empty_window_or_raw_tier_is_refused(window: int, standard_n: int) -> None:
    with pytest.raises(ValueError):
        LedgerWindowPlan(window).due(10, standard_n=standard_n)
