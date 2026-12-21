# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Mapping
from typing import Protocol, runtime_checkable


@runtime_checkable
class EngineDispatchConfigInterface(Protocol):
    """`[engines]`'s dispatch keys (ADR-0079). A plain value: `from_data` builds it."""

    mode: str

    overflow_after_seconds: int

    paid_daily_cap: int

    slot_poll_seconds: int

    slots: Mapping[str, int]

    auto_window_hours: int

    auto_min_sessions: int

    auto_min_contention: float

    auto_max_age_hours: int
