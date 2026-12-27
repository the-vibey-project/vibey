# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from datetime import timedelta
from typing import Protocol, runtime_checkable


@runtime_checkable
class WaitTierPlanInterface(Protocol):
    @property
    def tiers_seconds(self) -> tuple[int, ...]: ...

    def choose(self, remaining: timedelta) -> int | None:
        """The delay tier for a wait of `remaining`, or None when nothing is left to wait."""
        ...
