# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Follows one run directory."""

from __future__ import annotations

from collections.abc import AsyncIterator, Callable
from pathlib import Path
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.contracts.engine_event import EngineEvent


@runtime_checkable
class RunDirTailerInterface(Protocol):
    def tail(
        self, run_dir: Path, *, run_id: object, exit_code: Callable[[], int | None]
    ) -> AsyncIterator[EngineEvent]:
        """The run's events until it records a terminal status, or its process has
        exited without one."""
        ...
