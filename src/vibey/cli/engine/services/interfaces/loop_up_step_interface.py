# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contract of `vibey up`'s loop-service step (vibey#1029). Interfaces declare; they never
consume."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class LoopUpStepInterface(Protocol):
    def run(self, *, timeout: float, enabled: bool, dry_run: bool) -> None:
        """Start each loop service this install needs and that nothing serves, and wait until
        it consumes. Silent outside service mode. Raises `typer.Exit(1)` when one cannot be
        served."""
        ...
