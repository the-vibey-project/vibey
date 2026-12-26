# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A surface lane's read concurrency chosen from its measured read latency (ADR-0047 section 4,
issue #618)."""

import pytest
from hypothesis import given
from hypothesis import strategies as st

from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.lane_capacity_band import LaneCapacityBand
from vibey.domain.engine.services.interfaces.lane_capacity_tuning_interface import (
    LaneCapacityTuningInterface,
)
from vibey.domain.engine.services.lane_capacity import LaneCapacity
from vibey.domain.engine.services.lane_capacity_tuning import LaneCapacityTuning
from vibey.domain.engine.services.ledger import Ledger
from vibey.domain.engine.services.publication_policy import PublicationPolicy

T = LaneCapacityTuning()


def test_capacity_grows_under_target() -> None:
    assert T.next_prefetch(current=64, read_latencies=[0.01] * 50) == 72
    assert T.next_prefetch(current=64, read_latencies=[0.05] * 50) == 72  # at target is under


def test_capacity_halves_over_target() -> None:
    assert T.next_prefetch(current=64, read_latencies=[0.2] * 50) == 32
    assert T.next_prefetch(current=65, read_latencies=[0.2] * 50) == 32


def test_capacity_is_clamped() -> None:
    assert T.next_prefetch(current=256, read_latencies=[0.01] * 50) == 256
    assert T.next_prefetch(current=250, read_latencies=[0.01] * 50) == 256
    assert T.next_prefetch(current=1, read_latencies=[0.2] * 50) == 1
    assert T.next_prefetch(current=3, read_latencies=[0.2] * 50) == 1


def test_too_few_samples_keep_current() -> None:
    assert T.next_prefetch(current=64, read_latencies=[0.01] * 49) == 64
    assert T.next_prefetch(current=999, read_latencies=[0.01] * 49) == 256
    assert T.next_prefetch(current=0, read_latencies=[]) == 1


def test_only_positive_finite_samples_count() -> None:
    mixed = [0.01] * 49 + [0.0, -1.0, float("inf"), float("nan")]
    assert T.next_prefetch(current=64, read_latencies=mixed) == 64
    assert T.next_prefetch(current=64, read_latencies=[*mixed, 0.01]) == 72


def test_p95_nearest_rank() -> None:
    band = LaneCapacityBand(min_samples=1, target_p95_seconds=19.5)
    tuning = LaneCapacityTuning(band)
    twenty = [float(n) for n in range(1, 21)]
    # Nearest rank of 20 samples is ceil(0.95 * 20) = 19, so p95 is 19.0 -- under 19.5: grow.
    assert tuning.next_prefetch(current=8, read_latencies=twenty) == 16
    # A target just under 19 shrinks it, so the rank cannot have been the 20th sample.
    just_under = LaneCapacityTuning(LaneCapacityBand(min_samples=1, target_p95_seconds=18.9))
    assert just_under.next_prefetch(current=8, read_latencies=twenty) == 4
    # The order the samples arrive in does not matter.
    assert tuning.next_prefetch(current=8, read_latencies=list(reversed(twenty))) == 16
    # One sample: its own rank.
    assert (
        LaneCapacityTuning(LaneCapacityBand(min_samples=1)).next_prefetch(
            current=8, read_latencies=[0.01]
        )
        == 16
    )


@given(
    st.integers(-5, 1000),
    st.lists(st.floats(), max_size=120),
)
def test_the_result_is_always_inside_the_band(current: int, samples: list[float]) -> None:
    assert 1 <= T.next_prefetch(current=current, read_latencies=samples) <= 256


@pytest.mark.parametrize(
    ("change", "match"),
    [
        ({"min_prefetch": 0}, "min_prefetch"),
        ({"min_prefetch": 9, "max_prefetch": 8}, "max_prefetch"),
        ({"target_p95_seconds": 0.0}, "target_p95_seconds"),
        ({"step": 0}, "step"),
        ({"min_samples": 0}, "min_samples"),
    ],
)
def test_invalid_band_is_refused(change: dict[str, float], match: str) -> None:
    with pytest.raises(ValueError, match=match):
        LaneCapacityBand(**change)  # type: ignore[arg-type]


def test_a_band_with_equal_limits_is_accepted() -> None:
    assert LaneCapacityBand(min_prefetch=4, max_prefetch=4).max_prefetch == 4


def test_the_event_kind_is_appended_and_withheld_on_purpose() -> None:
    kind = EventKind.LANE_CAPACITY_CHANGED
    assert kind.value == "LaneCapacityChanged"
    kinds = list(EventKind)
    assert kinds.index(kind) < kinds.index(EventKind.WEIGHTS_DERIVED)
    assert Ledger.event_kind_parser().parse(kind.value) is kind
    assert kind in PublicationPolicy.WITHHELD_KINDS


def test_tuning_satisfies_its_interface() -> None:
    assert isinstance(LaneCapacityTuning(), LaneCapacityTuningInterface)
    assert isinstance(LaneCapacity.lane_capacity(), LaneCapacityTuningInterface)
