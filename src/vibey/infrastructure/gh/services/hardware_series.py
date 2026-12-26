# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Hardware stability and reliability, judged over a series of pressure samples (#797, #134).

Each `measure` appends one `hardware_sample` line to the fit journal and reads the last
`window` of them back. The line is a measurement, never an estimate, and its kind keeps it
out of the fit loop's observations. A series shorter than `minimum` is unknown (10.f).

- **Stability** is the smaller of two readings: one minus the coefficient of variation of
  free memory, and the share of intervals that wrote nothing to swap.
- **Reliability** is the mean headroom: per sample, the smaller of CPU headroom
  (`1 - load / cpus`) and the machine's own thermal statement.
"""

from __future__ import annotations

import math
import statistics
from collections.abc import Sequence
from dataclasses import asdict
from itertools import pairwise
from typing import TYPE_CHECKING, Any

from vibey.infrastructure.gh.models.coordinate import Coordinate
from vibey.infrastructure.gh.services.interfaces.hardware_series_interface import (
    HardwareSeriesInterface,
)
from vibey.infrastructure.gh.services.pressure_samplers import PressureSamplers

if TYPE_CHECKING:
    from vibey.infrastructure.gh.repositories.interfaces.fit_journal_interface import (
        FitJournalInterface,
    )
    from vibey.infrastructure.gh.services.interfaces.pressure_sampler_interface import (
        PressureSamplerInterface,
    )
    from vibey.infrastructure.gh.services.interfaces.stage_interface import StageInterface


class HardwareSeries(HardwareSeriesInterface):
    """Keeps the series in `journal` and judges its last `window` samples."""

    _KIND = "hardware_sample"

    def __init__(
        self,
        journal: FitJournalInterface,
        *,
        sampler: PressureSamplerInterface | None = None,
        window: int = 32,
        minimum: int = 3,
    ) -> None:
        self._journal = journal
        self._sampler = sampler
        self._window = window
        self._minimum = minimum

    def measure(
        self, stages: Sequence[StageInterface], *, offline: bool, at: float
    ) -> tuple[Coordinate, Coordinate]:
        del stages, offline  # the machine is read whatever the path, and it never leaves it
        sampler = self._sampler or PressureSamplers().for_platform()
        entry: dict[str, object] = {"kind": self._KIND, "at": at, **asdict(sampler.sample())}
        self._journal.append(entry)
        series: list[dict[str, Any]] = self._journal.entries(self._KIND, last=self._window)
        if not series or series[-1] != entry:
            # No journal, or one that could not be written: this sample still counts.
            series = [*series, entry][-self._window :]
        return self._stability(series, at), self._reliability(series, at)

    def _where(self) -> str:
        if self._journal.path is None:
            return "with no journal (--no-journal keeps no series)"
        return f"in the fit journal ({self._journal.path})"

    def _stability(self, series: Sequence[dict[str, Any]], at: float) -> Coordinate:
        count = len(series)
        if count < self._minimum:
            return Coordinate(
                "hardware",
                "stability",
                None,
                f"{count} hardware sample(s) {self._where()}; stability is variance over a"
                f" series and needs at least {self._minimum}",
                at,
            )
        free = [s["free_fraction"] for s in series if self._finite(s.get("free_fraction"))]
        if len(free) < self._minimum:
            return Coordinate(
                "hardware",
                "stability",
                None,
                f"this machine stated its free memory in {len(free)} of {count} sample(s);"
                f" stability needs {self._minimum}",
                at,
            )
        mean = statistics.fmean(free)
        spread = statistics.pstdev(free)
        cv = spread / mean if mean > 0 else 1.0
        parts = [max(0.0, 1.0 - cv)]
        text = f"over {count} samples free memory was {mean:.1%} ± {spread:.1%} (cv {cv:.3f})"
        # A smaller counter is a reset by a reboot, not an interval.
        steps = [
            later - earlier
            for earlier, later in pairwise(s.get("swapouts") for s in series)
            if type(earlier) is int and type(later) is int and later >= earlier
        ]
        if steps:
            quiet = steps.count(0)
            parts.append(quiet / len(steps))
            text += f"; {quiet} of {len(steps)} interval(s) wrote nothing to swap"
        else:
            text += "; swap writes were not stated, so free memory alone is judged"
        return Coordinate("hardware", "stability", round(min(parts), 4), text, at)

    def _reliability(self, series: Sequence[dict[str, Any]], at: float) -> Coordinate:
        count = len(series)
        if count < self._minimum:
            return Coordinate(
                "hardware",
                "reliability",
                None,
                f"{count} hardware sample(s) {self._where()}; reliability is the headroom held"
                f" across a series and needs at least {self._minimum}",
                at,
            )
        values: list[float] = []
        heats: list[float] = []
        for sample in series:
            headrooms: list[float] = []
            load, cpus = sample.get("load_1m"), sample.get("cpus")
            if (
                isinstance(load, int | float)
                and isinstance(cpus, int | float)
                and self._finite(load)
                and self._finite(cpus)
                and cpus > 0
            ):
                headrooms.append(self._unit(1.0 - load / cpus))
            thermal = sample.get("thermal")
            if isinstance(thermal, int | float) and self._finite(thermal):
                heats.append(thermal)
                headrooms.append(self._unit(thermal))
            if headrooms:
                values.append(min(headrooms))
        if len(values) < self._minimum:
            return Coordinate(
                "hardware",
                "reliability",
                None,
                f"CPU load and thermal state were stated in {len(values)} of {count}"
                f" sample(s); reliability needs {self._minimum}",
                at,
            )
        mean = statistics.fmean(values)
        if not heats:
            heat = "thermal state not stated by this machine"
        elif min(heats) >= 1.0:
            heat = "never throttled"
        else:
            heat = f"throttled to {min(heats):.0%} at worst"
        return Coordinate(
            "hardware",
            "reliability",
            round(mean, 4),
            f"mean headroom {mean:.1%} over {len(values)} samples (CPU load against this"
            f" machine's CPUs); {heat}",
            at,
        )

    @staticmethod
    def _finite(value: object) -> bool:
        return (
            isinstance(value, int | float) and not isinstance(value, bool) and math.isfinite(value)
        )

    @staticmethod
    def _unit(value: float) -> float:
        return min(max(value, 0.0), 1.0)
