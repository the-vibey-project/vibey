# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""Execute one test run: bounded, logged and killed as a group (issue #453, ADR-0045
section 4)."""

import asyncio
import os
import time
from collections.abc import Mapping
from pathlib import Path

from vibey.infrastructure.engine.models.execution_outcome import ExecutionOutcome
from vibey.infrastructure.engine.services.interfaces.machine_load_reader_interface import (
    MachineLoadReaderInterface,
)
from vibey.infrastructure.engine.services.interfaces.process_reaper_interface import (
    ProcessReaperInterface,
)
from vibey.infrastructure.engine.services.interfaces.test_harness_run_executor_interface import (
    TestHarnessRunExecutorInterface,
)
from vibey.infrastructure.engine.services.machine_load_reader import MachineLoadReader


class TestHarnessRunExecutor(TestHarnessRunExecutorInterface):
    """The command runs in a session of its own, so the whole group can be killed, with all
    its output in one log file. The kill is the family's `ProcessReaper`."""

    __test__ = False

    def __init__(
        self,
        *,
        reaper: ProcessReaperInterface,
        load: MachineLoadReaderInterface | None = None,
        tail_bytes: int = 65536,
    ) -> None:
        self._reaper = reaper
        self._load = load or MachineLoadReader()
        self._tail_bytes = tail_bytes
        self._running: asyncio.subprocess.Process | None = None

    async def run(
        self,
        *,
        argv: tuple[str, ...],
        cwd: Path,
        env: Mapping[str, str],
        bound_seconds: float,
        log_path: Path,
        pass_fds: tuple[int, ...] = (),
    ) -> ExecutionOutcome:
        load_before = self._load.read()
        start = time.monotonic()
        exit_code: int | None = None
        timed_out = unexecutable = False
        detail = ""
        log = os.open(log_path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        try:
            try:
                process = await asyncio.create_subprocess_exec(
                    *argv,
                    cwd=str(cwd),
                    env=dict(env),
                    stdin=asyncio.subprocess.DEVNULL,
                    stdout=log,
                    stderr=asyncio.subprocess.STDOUT,
                    start_new_session=True,
                    pass_fds=pass_fds,
                )
            except OSError as exc:
                unexecutable = True
                detail = f"cannot execute {argv[0]}: {exc}"
            else:
                self._running = process
                try:
                    await asyncio.wait_for(process.wait(), bound_seconds)
                except TimeoutError:
                    await self._reaper.kill_and_reap(process)
                    timed_out = True
                    detail = f"exceeded the run bound of {bound_seconds:g}s"
                except BaseException:
                    # Cancelled: the run's group must not outlive the caller's interest in it.
                    await self._reaper.kill_and_reap(process)
                    raise
                finally:
                    self._running = None
                exit_code = process.returncode
        finally:
            os.close(log)
        return ExecutionOutcome(
            exit_code=exit_code,
            timed_out=timed_out,
            unexecutable=unexecutable,
            detail=detail,
            duration_seconds=time.monotonic() - start,
            output_tail=self.tail(log_path),
            load_before=load_before,
            load_after=self._load.read(),
        )

    def tail(self, log_path: Path) -> str:
        """The last `tail_bytes` of the log, or nothing when there is none."""
        try:
            with log_path.open("rb") as handle:
                size = handle.seek(0, os.SEEK_END)
                handle.seek(max(0, size - self._tail_bytes))
                data = handle.read(self._tail_bytes)
        except FileNotFoundError:
            return ""
        return data.decode("utf-8", errors="replace")

    async def stop(self) -> bool:
        process = self._running
        if process is None:
            return False
        await self._reaper.kill_and_reap(process)
        return True
