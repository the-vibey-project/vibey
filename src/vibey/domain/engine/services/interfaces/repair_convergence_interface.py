# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `RepairConvergence` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from datetime import datetime
from typing import Protocol, runtime_checkable


@runtime_checkable
class RepairConvergenceInterface(Protocol):
    @staticmethod
    def failure_signature(text: str) -> str:
        """The failure with everything that changes between identical failures taken out."""
        ...

    @staticmethod
    def failures_since(
        history: Iterable[tuple[datetime, str]], since: datetime | None
    ) -> list[str]:
        """The failure texts raised after `since`, oldest first; all of them when `since` is None."""
        ...

    @staticmethod
    def is_not_converging(previous: Sequence[str], current: str, *, repeats: int = ...) -> bool:
        """Whether `current` reads the same as the last `repeats` of the `previous` failures."""
        ...

    @staticmethod
    def not_converging_prompt(item_id: str, stage: str, repairs: int, detail: str) -> str:
        """What the parked gate says: the failure, how often it has repeated, and where to look."""
        ...
