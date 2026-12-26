# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Reads a stopped run's summary."""

from __future__ import annotations

from pathlib import Path
from typing import Protocol, runtime_checkable


@runtime_checkable
class StopSummaryReaderInterface(Protocol):
    async def read(self, run_dir: Path) -> tuple[str, bool]:
        """The summary, empty when none was written, and whether it carries the done marker."""
        ...
