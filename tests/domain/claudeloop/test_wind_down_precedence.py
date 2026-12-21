# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Wind-down precedence: what a *predicted* stop must never beat.

The whole safety argument for adding a predictive branch to a mature state
machine is that it sits last. Each test below pins one rung of that order, so
a future reordering fails loudly rather than silently turning a completed run
into a handoff.
"""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from vibey.domain.claudeloop.models.authentication_failed import AuthenticationFailed
from vibey.domain.claudeloop.models.available import Available
from vibey.domain.claudeloop.models.blocked import Blocked
from vibey.domain.claudeloop.models.budget import Budget
from vibey.domain.claudeloop.models.capacity_forecast import CapacityForecast
from vibey.domain.claudeloop.models.continue_model import ContinueModel
from vibey.domain.claudeloop.models.credits_exhausted import CreditsExhausted
from vibey.domain.claudeloop.models.done import Done
from vibey.domain.claudeloop.models.finish import Finish
from vibey.domain.claudeloop.models.phase import Phase
from vibey.domain.claudeloop.models.run_state import RunState
from vibey.domain.claudeloop.models.send_turn import SendTurn
from vibey.domain.claudeloop.models.wind_down import WindDown
from vibey.domain.claudeloop.models.wind_down_and_finish import WindDownAndFinish
from vibey.domain.claudeloop.models.window_exhausted import WindowExhausted
from vibey.domain.claudeloop.services.budget_ledger import BudgetLedger
from vibey.domain.claudeloop.services.headroom import Headroom
from vibey.domain.claudeloop.services.loop_support import LoopSupport

NOW = datetime(2026, 8, 15, 12, 0, tzinfo=UTC)


def _wind_down() -> WindDown:
    headroom = Headroom(0.05, "utilization", NOW)
    return WindDown(
        reason="headroom:utilization",
        forecast=CapacityForecast(
            binding=headroom,
            dimensions=(headroom,),
            turns_until_exhaustion=None,
            seconds_until_reset=None,
        ),
    )


def _state(**budget: object) -> RunState:
    return RunState(phase=Phase.RUNNING, ledger=BudgetLedger(budget=Budget(**budget)))  # type: ignore[arg-type]


def _decide(**kwargs: object) -> tuple[RunState, object]:
    params: dict[str, object] = {
        "capacity": Available(),
        "verdict": ContinueModel(),
        "now": NOW,
        "wind_down": _wind_down(),
    }
    params.update(kwargs)
    return LoopSupport.decide_after_turn(_state(), **params)  # type: ignore[arg-type]


def test_auth_failure_outranks_a_wind_down() -> None:
    """Waiting cannot fix credentials, and neither can handing off."""
    _, decision = _decide(capacity=AuthenticationFailed(detail="bad key"))
    assert isinstance(decision, Finish)
    assert decision.success is False


@pytest.mark.parametrize(
    "capacity",
    [WindowExhausted(rate_limit_type="tokens"), CreditsExhausted()],
    ids=["window", "credits"],
)
def test_a_real_rejection_outranks_a_predicted_one(capacity: object) -> None:
    """We are past forecasting: the limit already landed, so the existing
    waiting path owns it."""
    _, decision = _decide(capacity=capacity)
    assert not isinstance(decision, WindDownAndFinish)


def test_done_outranks_a_wind_down() -> None:
    """Never turn a completed run into a handoff -- there is nothing to hand."""
    state, decision = _decide(verdict=Done(summary="shipped"))
    assert isinstance(decision, Finish)
    assert decision.success is True
    assert state.phase is Phase.COMPLETE


def test_blocked_outranks_a_wind_down() -> None:
    state, decision = _decide(verdict=Blocked(reason="needs a human"))
    assert isinstance(decision, Finish)
    assert decision.success is False
    assert state.phase is Phase.FAILED


def test_an_exhausted_hard_cap_outranks_a_wind_down() -> None:
    """A cap is exact; a forecast is an estimate. The exact one wins."""
    state = RunState(
        phase=Phase.RUNNING,
        ledger=BudgetLedger(budget=Budget(max_turns=1)),
    )
    _, decision = LoopSupport.decide_after_turn(
        state, capacity=Available(), verdict=ContinueModel(), now=NOW, wind_down=_wind_down()
    )
    assert isinstance(decision, Finish)
    assert decision.reason == "budget exhausted"


def test_wind_down_fires_only_on_continue_available_and_not_exhausted() -> None:
    state, decision = _decide()
    assert isinstance(decision, WindDownAndFinish)
    assert decision.reason == "headroom:utilization"
    assert state.phase is Phase.HANDOFF


def test_no_wind_down_means_the_loop_behaves_exactly_as_before() -> None:
    """The predictive path is strictly additive; the reactive path is intact."""
    state, decision = _decide(wind_down=None)
    assert isinstance(decision, SendTurn)
    assert state.phase is Phase.RUNNING
