# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `SlowThresholds` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class SlowThresholdsInterface(Protocol):
    @staticmethod
    def default_slow_threshold(operation: str) -> float | None: ...

    @staticmethod
    def register_slow_threshold(operation: str, seconds: float) -> None: ...

    @staticmethod
    def reset_slow_thresholds() -> None: ...
