# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.contracts.process_result import ProcessResult


@runtime_checkable
class ProcessPortInterface(Protocol):
    def spawn(self, argv: Sequence[str], *, cwd: str) -> None:
        """Starts a detached process; never waits for it (never block on a human)."""
        ...

    def run(self, argv: Sequence[str], *, cwd: str, timeout: float) -> ProcessResult:
        """Runs a process to completion; a timeout or a missing binary is a failure."""
        ...
