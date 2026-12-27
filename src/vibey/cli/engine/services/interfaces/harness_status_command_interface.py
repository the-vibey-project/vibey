# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contract of `vibey test status`. Declares only."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import Protocol, runtime_checkable


@runtime_checkable
class HarnessStatusCommandInterface(Protocol):
    def run(self, *, as_json: bool, config: Path | None, environ: Mapping[str, str]) -> int:
        """Who holds the machine's lock, what is running and what was answered."""
        ...
