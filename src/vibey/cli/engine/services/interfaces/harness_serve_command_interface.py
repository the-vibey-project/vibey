# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contract for `vibey test-harness serve`. Declares only."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import Protocol, runtime_checkable


@runtime_checkable
class HarnessServeCommandInterface(Protocol):
    def run(self, *, config: Path | None, environ: Mapping[str, str]) -> int:
        """Serve the machine's queue until told to stop: 0, or 2 without a broker URL."""
        ...

    def request_stop(self) -> None:
        """Drain and stop (what the signal handler calls)."""
        ...
