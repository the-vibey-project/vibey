# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contract of the harness's run executor. Interfaces declare; they never consume."""

from collections.abc import Mapping
from pathlib import Path
from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class TestHarnessRunExecutorInterface(Protocol):
    async def run(
        self,
        *,
        argv: tuple[str, ...],
        cwd: Path,
        env: Mapping[str, str],
        bound_seconds: float,
        log_path: Path,
        pass_fds: tuple[int, ...] = (),
    ) -> Any:
        """One bounded execution, as an `ExecutionOutcome`."""
        ...

    def tail(self, log_path: Path) -> str:
        """The end of a run's log."""
        ...

    async def stop(self) -> bool:
        """Kill the run in flight; False when none is."""
        ...
