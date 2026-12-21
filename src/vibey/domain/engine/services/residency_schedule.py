# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from collections.abc import Sequence

from vibey.domain.engine.models.seat_load import SeatLoad
from vibey.domain.engine.services.interfaces.residency_schedule_interface import (
    ResidencyScheduleInterface,
)


class ResidencySchedule(ResidencyScheduleInterface):
    """When to change the resident seat (ADR-0046 §4). Pure: every age is an argument."""

    def next_seat(
        self,
        *,
        resident: str,
        resident_busy: bool,
        runs_since_switch: int,
        loads: Sequence[SeatLoad],
        max_wait_seconds: float,
        min_hold_runs: int,
    ) -> str | None:
        if resident_busy:
            return None
        others = [load for load in loads if load.seat != resident and load.depth > 0]
        if not others:
            return None
        resident_depth = next((load.depth for load in loads if load.seat == resident), 0)
        if resident_depth == 0:
            return max(others, key=self._wait).seat
        if runs_since_switch < min_hold_runs:
            return None
        starved = [load for load in others if self._wait(load) >= max_wait_seconds]
        if not starved:
            return None
        return max(starved, key=self._wait).seat

    @staticmethod
    def _wait(load: SeatLoad) -> float:
        return load.oldest_wait_seconds if load.oldest_wait_seconds is not None else 0.0
