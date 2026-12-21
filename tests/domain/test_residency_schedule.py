# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The residency schedule: when a waiting seat takes the resident model (ADR-0046 section 4)."""

from hypothesis import given
from hypothesis import strategies as st

from vibey.domain.engine.models.seat_load import SeatLoad
from vibey.domain.engine.services.interfaces.residency_schedule_interface import (
    ResidencyScheduleInterface,
)
from vibey.domain.engine.services.residency_schedule import ResidencySchedule

schedule = ResidencySchedule()


def _next(
    loads: list[SeatLoad],
    *,
    resident: str = "a",
    busy: bool = False,
    runs: int = 1,
    max_wait: float = 900.0,
    hold: int = 1,
) -> str | None:
    return schedule.next_seat(
        resident=resident,
        resident_busy=busy,
        runs_since_switch=runs,
        loads=loads,
        max_wait_seconds=max_wait,
        min_hold_runs=hold,
    )


def test_a_busy_resident_never_switches() -> None:
    assert _next([SeatLoad("a", 0, None), SeatLoad("b", 5, 5000.0)], busy=True) is None


def test_no_other_seat_with_work_never_switches() -> None:
    assert _next([SeatLoad("a", 3, 10.0), SeatLoad("b", 0, None)]) is None


def test_an_idle_resident_yields_to_the_longest_waiting_seat() -> None:
    loads = [SeatLoad("a", 0, None), SeatLoad("b", 2, 5.0), SeatLoad("c", 1, 9.0)]
    assert _next(loads, runs=0) == "c"


def test_ties_go_to_the_earlier_seat() -> None:
    loads = [SeatLoad("a", 0, None), SeatLoad("b", 1, 7.0), SeatLoad("c", 1, 7.0)]
    assert _next(loads) == "b"


def test_a_resident_missing_from_loads_counts_as_idle() -> None:
    assert _next([SeatLoad("b", 1, None)]) == "b"


def test_below_the_bound_the_resident_keeps_its_seat() -> None:
    assert _next([SeatLoad("a", 3, 1.0), SeatLoad("b", 2, 899.0)], runs=5) is None


def test_the_hold_prevents_a_switch_before_min_hold_runs() -> None:
    assert _next([SeatLoad("a", 3, 1.0), SeatLoad("b", 2, 901.0)], runs=0) is None


def test_the_starvation_bound_forces_a_switch_after_the_hold() -> None:
    assert _next([SeatLoad("a", 3, 1.0), SeatLoad("b", 2, 901.0)], runs=1) == "b"
    loads = [SeatLoad("a", 3, 1.0), SeatLoad("b", 1, 950.0), SeatLoad("c", 1, 1200.0)]
    assert _next(loads, runs=1) == "c"


def test_the_bound_is_inclusive() -> None:
    assert _next([SeatLoad("a", 3, 1.0), SeatLoad("b", 2, 900.0)], runs=1) == "b"


def test_unknown_wait_counts_as_zero() -> None:
    loads = [SeatLoad("a", 3, 1.0), SeatLoad("b", 2, None)]
    assert _next(loads, runs=1, max_wait=900.0) is None
    assert _next(loads, runs=1, max_wait=0.0) == "b"


seats = st.sampled_from(["a", "b", "c"])
seat_loads = st.builds(
    SeatLoad,
    seat=seats,
    depth=st.integers(0, 5),
    oldest_wait_seconds=st.none() | st.floats(0, 5000),
)


@given(
    resident=seats,
    busy=st.booleans(),
    runs=st.integers(0, 5),
    loads=st.lists(seat_loads, max_size=4),
    max_wait=st.floats(0, 2000),
    hold=st.integers(0, 3),
)
def test_next_seat_is_only_ever_a_waiting_other_seat(
    resident: str, busy: bool, runs: int, loads: list[SeatLoad], max_wait: float, hold: int
) -> None:
    chosen = _next(loads, resident=resident, busy=busy, runs=runs, max_wait=max_wait, hold=hold)
    if busy:
        assert chosen is None
    if chosen is not None:
        assert chosen != resident
        assert any(load.seat == chosen and load.depth > 0 for load in loads)


def test_classes_satisfy_their_interfaces() -> None:
    assert isinstance(ResidencySchedule(), ResidencyScheduleInterface)
    assert isinstance(SeatLoad("a", 0, None), SeatLoad)
