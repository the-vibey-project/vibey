# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import shlex
from collections.abc import Sequence
from pathlib import PurePath
from typing import Final

from vibey.infrastructure.engine.models.process_info import ProcessInfo
from vibey.infrastructure.engine.services.interfaces.worker_processes_interface import (
    WorkerProcessesInterface,
)


class WorkerProcesses(WorkerProcessesInterface):
    """Finding and stopping this user's `vibey worker` processes, and what they started.

    A worker that was killed, or whose terminal closed, can leave its jobs leased, and a worker that
    is still alive holds its leases by heartbeat: resetting the leases under it would run a job twice.
    `vibey recover --stop-workers` therefore stops every worker first, then resets, and refuses to
    reset while any survives.

    What counts as a worker is a command line: a `vibey` executable (or `python -m vibey...`) with
    `worker` after it. It is matched in this user's processes only, never this process or any of its
    ancestors, and the plan is shown before anything is signalled. A wrapper such as `caffeinate` or
    `uv run` carries the same words, so it is stopped with what it wrapped.
    """

    DEFAULT_GRACE_SECONDS: Final[float] = 10.0

    _POLL_SECONDS: Final[float] = 0.2

    @staticmethod
    def _parse_row(line: str) -> ProcessInfo | None:
        parts = line.split(None, 4)
        if len(parts) < 5:
            return None
        try:
            pid, ppid, uid = int(parts[0]), int(parts[1]), int(parts[2])
        except ValueError:
            return None
        try:
            argv = tuple(shlex.split(parts[4]))
        except ValueError:
            argv = tuple(parts[4].split())
        return ProcessInfo(pid=pid, ppid=ppid, uid=uid, state=parts[3], argv=argv)

    SHARED: Final[str] = "*"

    """A worker's scope when it serves every project (`--all-projects`)."""

    @staticmethod
    def _worker_arguments(argv: Sequence[str]) -> Sequence[str] | None:
        """What follows the word `worker` on a `vibey` command line, or None when it is not one."""
        for index, token in enumerate(argv):
            launches_vibey = PurePath(token).name == "vibey" or (
                index > 0 and argv[index - 1] == "-m" and token.split(".")[0] == "vibey"
            )
            if launches_vibey and "worker" in argv[index + 1 :]:
                return argv[index + 1 :][argv[index + 1 :].index("worker") + 1 :]
        return None

    @staticmethod
    def is_vibey_worker(argv: Sequence[str]) -> bool:
        """A `vibey` command line whose command is `worker`: the executable (or `-m vibey...`) and
        then, somewhere after it, the word `worker` on its own."""
        return WorkerProcesses._worker_arguments(argv) is not None

    @staticmethod
    def worker_scope(argv: Sequence[str]) -> str | None:
        """The project a worker was started for: its `--project` id (lower-cased), `SHARED` for
        `--all-projects`, or None for a bare worker, which serves the latest project.

        Only what follows `worker` is read: `uv run --project PATH vibey worker` names a Python
        project to uv, not a vibey one."""
        arguments = WorkerProcesses._worker_arguments(argv) or ()
        if "--all-projects" in arguments:
            return WorkerProcesses.SHARED
        for index, argument in enumerate(arguments):
            if argument == "--project" and index + 1 < len(arguments):
                return arguments[index + 1].lower()
            if argument.startswith("--project="):
                return argument.split("=", 1)[1].lower()
        return None

    @staticmethod
    def _ancestors(table: Sequence[ProcessInfo], pid: int) -> set[int]:
        by_pid = {row.pid: row for row in table}
        seen: set[int] = set()
        while pid in by_pid and pid not in seen:
            seen.add(pid)
            pid = by_pid[pid].ppid
        return seen

    @staticmethod
    def _descendants(
        table: Sequence[ProcessInfo], roots: set[int], excluded: set[int]
    ) -> list[ProcessInfo]:
        found: list[ProcessInfo] = []
        known = set(roots)
        grew = True
        while grew:
            grew = False
            for row in table:
                if row.ppid in known and row.pid not in known and row.pid not in excluded:
                    known.add(row.pid)
                    found.append(row)
                    grew = True
        return found
