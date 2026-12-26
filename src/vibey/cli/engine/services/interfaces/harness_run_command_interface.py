# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contract for `vibey test run`. Declares only."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import Protocol, runtime_checkable


@runtime_checkable
class HarnessRunCommandInterface(Protocol):
    def run(
        self,
        *,
        args: Sequence[str],
        gates: Sequence[str],
        fresh: bool,
        backend: str | None,
        wait_seconds: int | None,
        cwd: Path | None,
        config: Path | None,
        full_output: bool,
    ) -> int:
        """Ask the harness for one test run, print the answer, and return the exit code."""
        ...
