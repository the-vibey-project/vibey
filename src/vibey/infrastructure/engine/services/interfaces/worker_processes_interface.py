# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `WorkerProcesses` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol, runtime_checkable


@runtime_checkable
class WorkerProcessesInterface(Protocol):
    @staticmethod
    def is_vibey_worker(argv: Sequence[str]) -> bool:
        """A `vibey` command line whose command is `worker`: the executable (or `-m vibey...`) and then, somewhere after it, the word `worker` on its own."""
        ...

    @staticmethod
    def worker_scope(argv: Sequence[str]) -> str | None:
        """The project a worker was started for: its `--project` id (lower-cased), `SHARED` for `--all-projects`, or None for a bare worker, which serves the latest project."""
        ...
