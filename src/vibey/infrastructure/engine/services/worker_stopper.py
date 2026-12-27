# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import os
import signal
import time
from collections.abc import Callable, Sequence

from vibey.infrastructure.engine.models.process_info import ProcessInfo
from vibey.infrastructure.engine.models.stop_plan import StopPlan
from vibey.infrastructure.engine.models.stop_report import StopReport
from vibey.infrastructure.engine.services.interfaces.worker_stopper_interface import (
    WorkerStopperInterface,
)
from vibey.infrastructure.engine.services.ps_process_table import PsProcessTable
from vibey.infrastructure.engine.services.worker_processes import WorkerProcesses


class WorkerStopper(WorkerStopperInterface):
    """Declared by `interfaces/worker_processes_interface.py::WorkerStopperInterface`."""

    def __init__(
        self,
        *,
        table: PsProcessTable | None = None,
        kill: Callable[[int, int], None] = os.kill,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
        uid: int | None = None,
        pid: int | None = None,
    ) -> None:
        self._table = table if table is not None else PsProcessTable()
        self._kill = kill
        self._sleep = sleep
        self._clock = clock
        self._uid = os.getuid() if uid is None else uid
        self._pid = os.getpid() if pid is None else pid

    def plan(self, project_id: str | None = None, *, include_shared: bool = False) -> StopPlan:
        """Every worker of this user's, or with `project_id` only that project's.

        A scoped plan leaves shared workers running and names them in `left_running`, unless
        `include_shared` stops them too."""
        rows = list(self._table.snapshot())
        protected = WorkerProcesses._ancestors(rows, self._pid)
        candidates = tuple(
            row
            for row in rows
            if row.uid == self._uid
            and row.alive
            and row.pid not in protected
            and WorkerProcesses.is_vibey_worker(row.argv)
        )
        left_running: tuple[ProcessInfo, ...] = ()
        workers = candidates
        if project_id is not None:
            wanted = project_id.lower()
            shared = tuple(
                row
                for row in candidates
                if WorkerProcesses.worker_scope(row.argv) in (WorkerProcesses.SHARED, None)
            )
            workers = tuple(
                row
                for row in candidates
                if WorkerProcesses.worker_scope(row.argv) == wanted
                or (include_shared and row in shared)
            )
            left_running = () if include_shared else shared
        children = tuple(
            row
            for row in WorkerProcesses._descendants(rows, {w.pid for w in workers}, protected)
            if row.uid == self._uid and row.alive
        )
        return StopPlan(workers=workers, descendants=children, left_running=left_running)

    def stop(
        self, plan: StopPlan, *, grace_seconds: float = WorkerProcesses.DEFAULT_GRACE_SECONDS
    ) -> StopReport:
        wanted = [row.pid for row in plan.targets]
        for pid in reversed(wanted):  # what a worker started first, then the worker itself
            self._signal(pid, signal.SIGTERM)
        deadline = self._clock() + max(grace_seconds, 0.0)
        remaining = self._still_running(wanted)
        while remaining and self._clock() < deadline:
            self._sleep(WorkerProcesses._POLL_SECONDS)
            remaining = self._still_running(wanted)
        terminated = tuple(pid for pid in wanted if pid not in remaining)
        for pid in remaining:
            self._signal(pid, signal.SIGKILL)
        if remaining:
            self._sleep(WorkerProcesses._POLL_SECONDS)
        survivors = self._still_running(list(remaining))
        killed = tuple(pid for pid in remaining if pid not in survivors)
        return StopReport(terminated=terminated, killed=killed, survivors=tuple(survivors))

    def _still_running(self, pids: Sequence[int]) -> list[int]:
        alive = {row.pid for row in self._table.snapshot() if row.alive}
        return [pid for pid in pids if pid in alive]

    def _signal(self, pid: int, sig: signal.Signals) -> None:
        try:
            self._kill(pid, sig)
        except (ProcessLookupError, PermissionError):
            # Already gone, or not ours to signal: either way the next look at the process
            # table says whether it is still running, and a survivor stops the recovery.
            return
