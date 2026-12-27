# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import subprocess  # nosec B404 - fixed argv, never shell=True
from collections.abc import Callable, Sequence

from vibey.infrastructure.engine.models.process_info import ProcessInfo
from vibey.infrastructure.engine.services.interfaces.ps_process_table_interface import (
    PsProcessTableInterface,
)
from vibey.infrastructure.engine.services.worker_processes import WorkerProcesses


class PsProcessTable(PsProcessTableInterface):
    """The process table through `ps`, which macOS and Linux both have."""

    def __init__(
        self, *, run: Callable[..., subprocess.CompletedProcess[str]] = subprocess.run
    ) -> None:
        self._run = run

    def snapshot(self) -> Sequence[ProcessInfo]:
        result = self._run(
            ["ps", "-axo", "pid=,ppid=,uid=,stat=,command="],  # nosec B603 B607 - fixed argv
            capture_output=True,
            text=True,
            check=False,
        )
        return [
            row
            for row in map(WorkerProcesses._parse_row, result.stdout.splitlines())
            if row is not None
        ]
