# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contract for `vibey test-harness execute`. Declares only."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import Protocol, runtime_checkable


@runtime_checkable
class HarnessExecuteCommandInterface(Protocol):
    def run(self, *, request_file: Path, config: Path | None, environ: Mapping[str, str]) -> int:
        """Run one stored request and leave its answer in the store: 0, or 1 on a failure."""
        ...
