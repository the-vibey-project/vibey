# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Residency bounds tuned from measured model load and run times (ADR-0046 section 4).

The sovereign loop switches its resident model only between runs: when another seat's oldest
request has waited `max_wait_seconds` and at least `min_hold_runs` runs have finished since the
last switch. Both started as fixed defaults. Sub-doctrine 8.g names model residency among the
settings chosen from live evidence, never from assumption, so this rule derives them from the
measured seconds a model load and a run took -- and changes nothing without enough evidence.

Pure: the samples come from the caller; nothing here reads a clock or a ledger.
"""

from __future__ import annotations

import functools
from collections.abc import Sequence
from math import ceil
from statistics import median

from vibey.domain.engine.models.residency_bounds import ResidencyBounds
from vibey.domain.engine.models.residency_tuning_band import ResidencyTuningBand
from vibey.domain.engine.services.interfaces.residency_tuning_interface import (
    ResidencyTuningInterface,
)


class ResidencyTuning(ResidencyTuningInterface):
    """Derives residency bounds from measured load and run seconds. Stateless."""

    def __init__(self, band: ResidencyTuningBand = ResidencyTuningBand()) -> None:  # noqa: B008
        self._band = band

    def bounds(
        self,
        *,
        load_seconds: Sequence[float],
        run_seconds: Sequence[float],
        defaults: ResidencyBounds,
    ) -> ResidencyBounds:
        loads = [seconds for seconds in load_seconds if seconds > 0]
        runs = [seconds for seconds in run_seconds if seconds > 0]
        if len(loads) < self._band.min_samples or len(runs) < self._band.min_samples:
            return defaults
        load, run = median(loads), median(runs)
        band = self._band
        max_wait = min(
            max(band.wait_per_load * load, band.wait_floor_seconds), band.wait_ceiling_seconds
        )
        # When a load costs more than a run, hold for enough runs to repay it.
        min_hold = min(max(ceil(load / run), 1), band.hold_ceiling_runs)
        return ResidencyBounds(max_wait_seconds=max_wait, min_hold_runs=min_hold)

    @classmethod
    @functools.cache
    def residency_tuning(cls) -> ResidencyTuning:
        return ResidencyTuning()

    """Stateless, so one instance serves. Annotated with the interface so `mypy --strict` checks
the class against its seam."""
