# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `CommandMeter` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Callable
from typing import Protocol, runtime_checkable


@runtime_checkable
class CommandMeterInterface(Protocol):
    def run(self, command: str, action: str | None, call: Callable[[], int]) -> int:
        """Run `call`, record how long it took and how it ended, and return its result."""
        ...
