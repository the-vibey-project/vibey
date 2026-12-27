# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

import subprocess
from collections.abc import Sequence
from typing import Protocol, runtime_checkable


@runtime_checkable
class LoopAskRunnerInterface(Protocol):
    """Runs one `vibey loop ask` command to its end, or for at most `timeout` seconds."""

    def run(self, argv: Sequence[str], *, timeout: int) -> subprocess.CompletedProcess[str]:
        """Raises `TimeoutError` when the command does not finish in time."""
        ...
