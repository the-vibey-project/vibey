# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""ETERNITY's pacing (#1178): duty cycle, back-off, hysteresis, unmeasured signals."""

import dataclasses

import pytest

from vibey.domain.engine.models.eternity_envelope import EternityEnvelope
from vibey.domain.engine.models.eternity_state import EternityState
from vibey.domain.engine.models.host_reading import HostReading
from vibey.domain.engine.services.eternity_policy import EternityPolicy

ENVELOPE = EternityEnvelope()
CALM = HostReading(free_fraction=0.5, thermal=1.0, load_per_cpu=0.2, swapouts=100, on_ac=True)
POLICY = EternityPolicy()


def test_a_calm_host_runs_and_lists_the_swap_rate_as_unmeasured_on_the_first_look() -> None:
    decision = POLICY.judge(EternityState(), CALM, ENVELOPE, 10.0)
    assert decision.hold is None
    assert decision.unmeasured == ("swap rate",)
    assert (decision.state.duty, decision.state.swapouts, decision.state.swapouts_at) == (
        0.8,
        100,
        10.0,
    )


def test_an_unreadable_host_runs_and_says_every_signal_is_unmeasured() -> None:
    decision = POLICY.judge(EternityState(), HostReading(), ENVELOPE, 1.0)
    assert decision.hold is None
    assert decision.unmeasured == ("free memory", "thermals", "load", "swap rate", "power")
    assert decision.state.swapouts is None


@pytest.mark.parametrize(
    ("change", "said"),
    [
        ({"free_fraction": 0.1}, "free memory 10%"),
        ({"thermal": 0.6}, "thermally throttled to 60%"),
        ({"load_per_cpu": 1.5}, "load 1.50 per CPU"),
        ({"on_ac": False}, "running on battery"),
        ({"swapouts": 100 + 5000}, "swapping 5000 pages a minute"),
    ],
)
def test_each_strain_backs_off_and_names_itself(change: dict[str, float], said: str) -> None:
    first = POLICY.judge(EternityState(), CALM, ENVELOPE, 0.0).state
    decision = POLICY.judge(first, dataclasses.replace(CALM, **change), ENVELOPE, 60.0)
    assert decision.hold is not None and decision.hold.cause == "host"
    assert said in decision.hold.detail
    assert decision.state.rest_until == 120.0
    assert decision.state.strain == 1
    assert decision.state.duty == pytest.approx(0.7)


def test_the_back_off_doubles_is_capped_and_the_duty_cycle_has_a_floor() -> None:
    hot = dataclasses.replace(CALM, thermal=0.5)
    state = EternityState()
    waits = []
    now = 0.0
    for _ in range(7):
        state = POLICY.judge(state, hot, ENVELOPE, now).state
        waits.append(state.rest_until - now)
        now = state.rest_until
    assert waits == [60, 120, 240, 480, 900, 900, 900]
    assert state.duty == pytest.approx(0.3)


def test_recovery_needs_the_limit_cleared_by_the_margin() -> None:
    strained = EternityState(strain=1)
    near = HostReading(free_fraction=0.22, thermal=1.0, load_per_cpu=0.77, swapouts=None)
    decision = POLICY.judge(strained, near, ENVELOPE, 1.0)
    assert decision.hold is not None
    assert "free memory" in decision.hold.detail and "load" in decision.hold.detail
    clear = HostReading(free_fraction=0.5, thermal=1.0, load_per_cpu=0.5, on_ac=True)
    assert POLICY.judge(strained, clear, ENVELOPE, 1.0).state.strain == 0
    assert POLICY.judge(EternityState(), near, ENVELOPE, 1.0).hold is None


def test_a_look_inside_the_swap_window_keeps_the_baseline_and_claims_no_rate() -> None:
    first = POLICY.judge(EternityState(), CALM, ENVELOPE, 0.0).state
    soon = POLICY.judge(first, dataclasses.replace(CALM, swapouts=200), ENVELOPE, 0.01)
    assert soon.hold is None and soon.unmeasured == ("swap rate",)
    assert (soon.state.swapouts, soon.state.swapouts_at) == (100, 0.0)


def test_a_rest_is_held_until_it_ends_and_no_look_is_taken() -> None:
    decision = POLICY.judge(EternityState(rest_until=30.0), HostReading(), ENVELOPE, 10.0)
    assert decision.hold is not None
    assert (decision.hold.cause, decision.hold.detail) == ("rest", "resting for 20s")


def test_a_finished_lane_earns_rest_and_raises_the_duty_back_to_target() -> None:
    state = POLICY.finished(EternityState(), 80.0, ENVELOPE, 100.0)
    assert state.rest_until == pytest.approx(120.0)
    assert state.duty == 0.8
    lowered = POLICY.finished(EternityState(duty=0.5), 10.0, ENVELOPE, 0.0)
    assert (lowered.rest_until, lowered.duty) == (10.0, pytest.approx(0.6))
    assert POLICY.finished(EternityState(), -5.0, ENVELOPE, 3.0).rest_until == 3.0


@pytest.mark.parametrize(
    "bad",
    [
        {"duty_cycle": 0},
        {"duty_cycle": 1.2},
        {"duty_floor": 0.9},
        {"free_memory_floor": 2},
        {"thermal_floor": 1.5},
        {"load_ceiling": -1},
        {"backoff_seconds": True},
        {"require_ac": "yes"},
        {"recovery_margin": "x"},
        {"backoff_seconds": 100.0, "max_backoff_seconds": 10.0},
    ],
)
def test_an_envelope_out_of_range_is_refused(bad: dict[str, object]) -> None:
    with pytest.raises(ValueError, match="eternity"):
        EternityEnvelope(**bad)  # type: ignore[arg-type]


def test_a_host_that_need_not_be_on_mains_ignores_power() -> None:
    reading = dataclasses.replace(CALM, on_ac=False)
    decision = POLICY.judge(EternityState(), reading, EternityEnvelope(require_ac=False), 0.0)
    assert decision.hold is None and "power" not in decision.unmeasured
