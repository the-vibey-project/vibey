# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `UiThread` offers."""

from __future__ import annotations

from collections.abc import Callable
from typing import Protocol, runtime_checkable


@runtime_checkable
class UiThreadInterface(Protocol):
    @staticmethod
    def start(target: Callable[[], None]) -> None:
        """Run `target` beside the run, without holding the process open."""
        ...
