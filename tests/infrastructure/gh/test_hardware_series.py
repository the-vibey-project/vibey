# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`HardwareSeries`: hardware stability and reliability over a rolling series (#797)."""

from __future__ import annotations

from pathlib import Path

import pytest

from tests.fakes.fit_journal import InMemoryFitJournal
from tests.fakes.pressure_sampler import ScriptedPressureSampler
from vibey.infrastructure.gh.models.coordinate import Coordinate
from vibey.infrastructure.gh.models.estimate_config import EstimateConfig
from vibey.infrastructure.gh.models.pressure_reading import PressureReading
from vibey.infrastructure.gh.repositories.fit_journal import FitJournal
from vibey.infrastructure.gh.services.fitloop import Fitloop
from vibey.infrastructure.gh.services.hardware_series import HardwareSeries
from vibey.infrastructure.gh.services.infrastructure_gh_config import InfrastructureGhConfig
from vibey.infrastructure.gh.services.interfaces.hardware_series_interface import (
    HardwareSeriesInterface,
)
from vibey.infrastructure.gh.services.interfaces.material_probe_interface import (
    MaterialProbeInterface,
)


def reading(
    free: float | None = 0.25,
    swapouts: int | None = 100,
    load: float | None = 2.0,
    cpus: float | None = 8.0,
    thermal: float | None = None,
) -> PressureReading:
    return PressureReading(free, swapouts, load, cpus, thermal, "linux")


def measured(
    *readings: PressureReading, window: int = 32, minimum: int = 3
) -> tuple[Coordinate, Coordinate]:
    """The two coordinates after one `measure` per reading, stamped 1.0, 2.0, 3.0, ..."""
    series = HardwareSeries(
        InMemoryFitJournal(Path("fit.jsonl")),
        sampler=ScriptedPressureSampler(*readings),
        window=window,
        minimum=minimum,
    )
    found = [series.measure((), offline=True, at=float(at + 1)) for at in range(len(readings))]
    return found[-1]


def test_the_series_declares_its_seams() -> None:
    series = HardwareSeries(InMemoryFitJournal())

    assert isinstance(series, HardwareSeriesInterface)
    assert isinstance(series, MaterialProbeInterface)


def test_the_default_sampler_is_this_machines_own() -> None:
    journal = InMemoryFitJournal()

    HardwareSeries(journal).measure((), offline=True, at=1.0)

    (entry,) = journal.lines
    assert entry["kind"] == "hardware_sample"
    assert entry["platform"]


def test_each_estimate_appends_one_hardware_sample() -> None:
    journal = InMemoryFitJournal(Path("fit.jsonl"))

    found = HardwareSeries(journal, sampler=ScriptedPressureSampler(reading())).measure(
        (), offline=True, at=7.0
    )

    assert journal.lines == [
        {
            "kind": "hardware_sample",
            "at": 7.0,
            "free_fraction": 0.25,
            "swapouts": 100,
            "load_1m": 2.0,
            "cpus": 8.0,
            "thermal": None,
            "platform": "linux",
        }
    ]
    assert [(c.material, c.prop, c.measured_at) for c in found] == [
        ("hardware", "stability", 7.0),
        ("hardware", "reliability", 7.0),
    ]


def test_a_short_series_leaves_both_unknown() -> None:
    stability, reliability = measured(reading(), reading())

    assert (stability.value, reliability.value) == (None, None)
    assert stability.source == (
        "2 hardware sample(s) in the fit journal (fit.jsonl); stability is variance over a"
        " series and needs at least 3"
    )
    assert "reliability is the headroom held across a series" in reliability.source


def test_a_steady_machine_is_stable() -> None:
    stability, _ = measured(reading(), reading(), reading())

    assert stability.value == 1.0
    assert "(cv 0.000)" in stability.source
    assert "2 of 2 interval(s) wrote nothing to swap" in stability.source


def test_swinging_memory_and_swap_writes_lower_stability() -> None:
    stability, _ = measured(
        reading(free=0.1, swapouts=100),
        reading(free=0.3, swapouts=150),
        reading(free=0.2, swapouts=150),
    )

    assert stability.value == 0.5


def test_swinging_memory_alone_lowers_stability() -> None:
    stability, _ = measured(reading(free=0.1), reading(free=0.3), reading(free=0.2))

    assert stability.value == 0.5918


def test_a_reset_swap_counter_is_not_an_interval() -> None:
    stability, _ = measured(reading(swapouts=500), reading(swapouts=10), reading(swapouts=10))

    assert "1 of 1 interval(s) wrote nothing to swap" in stability.source
    assert stability.value == 1.0


def test_unstated_swap_leaves_free_memory_to_judge() -> None:
    stability, _ = measured(*[reading(swapouts=None)] * 3)

    assert stability.value == 1.0
    assert "swap writes were not stated" in stability.source


def test_no_free_memory_at_all_is_not_stable() -> None:
    stability, _ = measured(*[reading(free=0.0, swapouts=None)] * 3)

    assert stability.value == 0.0


def test_unstated_free_memory_leaves_stability_unknown() -> None:
    stability, _ = measured(*[reading(free=None)] * 3)

    assert stability.value is None
    assert "free memory in 0 of 3 sample(s)" in stability.source


@pytest.mark.parametrize(
    ("thermals", "value", "heat"),
    [
        ((None, None, 0.7), 0.7, "throttled to 70% at worst"),
        ((1.0, 1.0, 1.0), 0.75, "never throttled"),
        ((None, None, None), 0.75, "thermal state not stated by this machine"),
    ],
)
def test_reliability_is_the_headroom_held_across_the_series(
    thermals: tuple[float | None, ...], value: float, heat: str
) -> None:
    _, reliability = measured(*[reading(thermal=thermal) for thermal in thermals])

    assert reliability.value == pytest.approx((0.75 + 0.75 + min(value, 0.75)) / 3, abs=1e-4)
    assert heat in reliability.source
    assert "over 3 samples" in reliability.source


def test_heat_alone_states_the_headroom() -> None:
    _, reliability = measured(*[reading(load=None, thermal=0.5)] * 3)

    assert reliability.value == 0.5


def test_unstated_load_and_heat_leave_reliability_unknown() -> None:
    _, reliability = measured(*[reading(load=None, cpus=None)] * 3)

    assert reliability.value is None
    assert "stated in 0 of 3 sample(s)" in reliability.source


def test_the_window_bounds_the_series() -> None:
    stability, _ = measured(*[reading(free=0.9)] * 2, *[reading()] * 3, window=3)

    assert stability.value == 1.0


def test_without_a_journal_the_series_is_this_sample() -> None:
    series = HardwareSeries(FitJournal(None), sampler=ScriptedPressureSampler(reading()))

    stability, reliability = series.measure((), offline=True, at=1.0)

    assert (stability.value, reliability.value) == (None, None)
    assert "1 hardware sample(s) with no journal (--no-journal keeps no series)" in stability.source


def test_the_series_is_kept_in_the_real_fit_journal(tmp_path: Path) -> None:
    path = tmp_path / "fit.jsonl"
    path.write_text(
        '{"kind": "observation", "payload_bytes": 1024, "elapsed_s": 60.0, "concurrent": 1,'
        ' "model": "m"}\n',
        encoding="utf-8",
    )
    series = HardwareSeries(FitJournal(path), sampler=ScriptedPressureSampler(reading()))

    for at in (1.0, 2.0, 3.0):
        stability, _ = series.measure((), offline=True, at=at)

    assert stability.value == 1.0
    lines = path.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 4
    assert sum('"hardware_sample"' in line for line in lines) == 3
    assert len(Fitloop.recorded_observations(path, "m")) == 1


def test_the_hardware_bounds_are_configuration(tmp_path: Path) -> None:
    (tmp_path / ".vibey-gh.toml").write_text(
        "[estimate]\nhardware_window = 10\nhardware_minimum = 4\n", encoding="utf-8"
    )

    loaded = InfrastructureGhConfig.load_config(tmp_path).estimate

    assert (loaded.hardware_window, loaded.hardware_minimum) == (10, 4)
    assert (EstimateConfig().hardware_window, EstimateConfig().hardware_minimum) == (32, 3)


@pytest.mark.parametrize(
    ("keys", "message"),
    [
        ({"hardware_window": 0}, "at least 1"),
        ({"hardware_minimum": True}, "at least 1"),
        ({"hardware_window": 2, "hardware_minimum": 3}, "must not exceed"),
    ],
)
def test_malformed_hardware_bounds_are_refused(keys: dict[str, int], message: str) -> None:
    with pytest.raises(ValueError, match=message):
        EstimateConfig(**keys)
