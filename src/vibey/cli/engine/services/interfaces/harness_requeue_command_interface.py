# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contract of `vibey test requeue`. Declares only."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import Protocol, runtime_checkable


@runtime_checkable
class HarnessRequeueCommandInterface(Protocol):
    def run(
        self,
        *,
        run_id: str,
        wait_seconds: int | None,
        full_output: bool,
        config: Path | None,
        environ: Mapping[str, str],
    ) -> int:
        """Answer one dead letter with a granted run, and exit with that run's code."""
        ...
