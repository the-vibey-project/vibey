# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.seat_load import SeatLoad


@runtime_checkable
class ResidencyScheduleInterface(Protocol):
    """When to change the resident seat; pure, every age is an argument."""

    def next_seat(
        self,
        *,
        resident: str,
        resident_busy: bool,
        runs_since_switch: int,
        loads: Sequence[SeatLoad],
        max_wait_seconds: float,
        min_hold_runs: int,
    ) -> str | None: ...
