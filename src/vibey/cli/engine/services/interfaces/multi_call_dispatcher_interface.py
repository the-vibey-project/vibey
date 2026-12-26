# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `MultiCallDispatcher` offers: interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol, runtime_checkable


@runtime_checkable
class MultiCallDispatcherInterface(Protocol):
    def command_for(self, argv: Sequence[str]) -> tuple[str, list[str]]:
        """`(script, its arguments)`; `ValueError` when `--as` names no known script."""
        ...

    def main(self, argv: Sequence[str]) -> int:
        """Run that script and return its exit code; 2 when `--as` names none."""
        ...
