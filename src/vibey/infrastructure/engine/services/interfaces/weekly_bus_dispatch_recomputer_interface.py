# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class WeeklyBusDispatchRecomputerInterface(Protocol):
    """Recomputes the winner at most once per seven days."""

    async def run_once_if_due(self) -> bool: ...
