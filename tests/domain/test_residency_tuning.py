# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""Residency bounds tuned from measured load and run times (issue #704, ADR-0046 section 4)."""

import pytest

from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.residency_bounds import ResidencyBounds
from vibey.domain.engine.models.residency_tuning_band import ResidencyTuningBand
from vibey.domain.engine.services.interfaces.residency_tuning_interface import (
    ResidencyTuningInterface,
)
from vibey.domain.engine.services.ledger import Ledger
from vibey.domain.engine.services.publication_policy import PublicationPolicy
from vibey.domain.engine.services.residency_tuning import ResidencyTuning

DEFAULTS = ResidencyBounds(max_wait_seconds=900.0, min_hold_runs=1)


def _bounds(loads: list[float], runs: list[float]) -> ResidencyBounds:
    return ResidencyTuning().bounds(load_seconds=loads, run_seconds=runs, defaults=DEFAULTS)


def test_bounds_follow_measured_load_and_run() -> None:
    assert _bounds([30.0] * 5, [60.0] * 5) == ResidencyBounds(600.0, 1)


def test_hold_repays_an_expensive_load() -> None:
    assert _bounds([30.0] * 5, [10.0] * 5).min_hold_runs == 3


def test_hold_is_capped_at_the_ceiling() -> None:
    assert _bounds([300.0] * 5, [1.0] * 5).min_hold_runs == 10


def test_wait_is_clamped() -> None:
    assert _bounds([1.0] * 5, [60.0] * 5).max_wait_seconds == 120
    assert _bounds([400.0] * 5, [60.0] * 5).max_wait_seconds == 3600


def test_the_median_ignores_one_outlier() -> None:
    assert _bounds([30.0, 30.0, 30.0, 30.0, 9000.0], [60.0] * 5).max_wait_seconds == 600.0


def test_too_few_samples_keep_the_defaults() -> None:
    assert _bounds([30.0] * 4, [60.0] * 5) == DEFAULTS
    assert _bounds([30.0] * 5, [60.0] * 4) == DEFAULTS


def test_non_positive_samples_are_ignored() -> None:
    # Dropped before counting: five loads of which two are unusable leave three, too few.
    assert _bounds([30.0, 30.0, 30.0, 0.0, -5.0], [60.0] * 5) == DEFAULTS
    # ...while unusable extras beside enough good ones change nothing.
    assert _bounds([30.0] * 5 + [0.0, -1.0], [60.0] * 5 + [0.0]) == ResidencyBounds(600.0, 1)


def test_a_band_sets_how_much_evidence_is_enough() -> None:
    tuning = ResidencyTuning(ResidencyTuningBand(min_samples=2))
    result = tuning.bounds(load_seconds=[30.0, 30.0], run_seconds=[60.0, 60.0], defaults=DEFAULTS)
    assert result == ResidencyBounds(600.0, 1)


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"min_samples": 0}, "min_samples must be at least 1"),
        ({"wait_per_load": 0.0}, "wait_per_load must be positive"),
        ({"wait_floor_seconds": 0.0}, "wait_floor_seconds must be positive"),
        (
            {"wait_floor_seconds": 500.0, "wait_ceiling_seconds": 100.0},
            "must not exceed wait_ceiling_seconds",
        ),
        ({"hold_ceiling_runs": 0}, "hold_ceiling_runs must be at least 1"),
    ],
)
def test_invalid_band_is_refused(change: dict[str, float], message: str) -> None:
    with pytest.raises(ValueError, match=message):
        ResidencyTuningBand(**change)  # type: ignore[arg-type]


def test_tuning_satisfies_its_interface() -> None:
    assert isinstance(ResidencyTuning(), ResidencyTuningInterface)
    assert isinstance(ResidencyTuning.residency_tuning(), ResidencyTuningInterface)


def test_the_tuned_event_kind_keeps_its_value_and_its_place() -> None:
    # Kinds are only ever appended, so a later kind sits behind this one.
    kinds = list(EventKind)
    assert EventKind.RESIDENCY_TUNED.value == "ResidencyTuned"
    assert kinds.index(EventKind.RESIDENCY_TUNED) < kinds.index(EventKind.LOOP_ROUTED)


def test_the_tuned_event_kind_round_trips_and_is_withheld_on_purpose() -> None:
    kind = EventKind.RESIDENCY_TUNED
    assert Ledger.event_kind_parser().parse(kind.value) is kind
    # Measured load and run seconds describe the operator's own hardware.
    assert kind in PublicationPolicy.WITHHELD_KINDS
    assert (
        kind not in PublicationPolicy.DEFAULT_ALLOWLIST
        and kind not in PublicationPolicy.ENGINE_CHATTER
    )
