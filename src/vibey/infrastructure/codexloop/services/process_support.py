# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import os
import signal
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import TYPE_CHECKING, Final

import anyio
from anyio import EndOfStream
from anyio.abc import ByteReceiveStream, Process

from vibey.domain.codexloop.models.codex_binary_error import CodexBinaryError
from vibey.infrastructure.codexloop.models.process_result import ProcessResult
from vibey.infrastructure.codexloop.services._stdout_collector import _StdoutCollector
from vibey.infrastructure.codexloop.services.interfaces.process_support_interface import (
    ProcessSupportInterface,
)

if TYPE_CHECKING:
    from vibey.infrastructure.codexloop.services._stderr_tail import _StderrTail


class ProcessSupport(ProcessSupportInterface):
    """Supervised ``codex`` subprocess: concurrent pumps and process-group teardown.

    ``ProcessResult.stderr_tail`` is the last :data:`STDERR_TAIL_BYTES` (8 KiB) of
    stderr, not the full stream. Oversized stdout lines are truncated to
    ``max_line_bytes`` and counted in ``truncated_lines``; they never raise and
    never accumulate past that ceiling.
    """

    STDERR_TAIL_BYTES: Final[int] = 8 * 1024

    _KILL_GRACE_SECONDS: Final[float] = 0.5

    _RECEIVE_CHUNK: Final[int] = 8192

    @staticmethod
    async def run_codex(
        argv: Sequence[str],
        *,
        cwd: str | Path,
        env: Mapping[str, str],
        timeout: float,
        max_line_bytes: int,
    ) -> ProcessResult:
        """Run ``argv`` (no shell) with concurrent stdout/stderr pumps.

        The child is started in its own session (``start_new_session=True``) so
        timeout and cancellation send ``SIGTERM`` then ``SIGKILL`` to the whole
        process group. Stdin is ``DEVNULL`` (not a TTY; reads return EOF).
        """
        from vibey.infrastructure.codexloop.services._stderr_tail import _StderrTail

        if not argv:
            raise CodexBinaryError("argv must be a non-empty list")

        stdout_collector = _StdoutCollector(max_line_bytes)
        stderr_collector = _StderrTail()
        # Child stdin is not a TTY; reads return EOF immediately.
        devnull_fd = os.open(os.devnull, os.O_RDONLY)
        try:
            process = await anyio.open_process(
                list(argv),
                stdin=devnull_fd,
                cwd=os.fspath(cwd),
                env=dict(env),
                start_new_session=True,
            )
        finally:
            os.close(devnull_fd)
        try:
            with anyio.fail_after(timeout):
                async with anyio.create_task_group() as tg:
                    if process.stdout is not None:  # pragma: no branch
                        tg.start_soon(
                            ProcessSupport._pump_stdout,
                            process.stdout,
                            stdout_collector,
                            max_line_bytes,
                        )
                    if process.stderr is not None:  # pragma: no branch
                        tg.start_soon(ProcessSupport._pump_stderr, process.stderr, stderr_collector)
                    await process.wait()
        except TimeoutError:
            await ProcessSupport._terminate_group(process)
            raise CodexBinaryError(f"timed out after {timeout}s") from None
        except BaseException:
            await ProcessSupport._terminate_group(process)
            raise
        else:
            code = process.returncode
            return ProcessResult(
                stdout_lines=stdout_collector.lines,
                stderr_tail=stderr_collector.text(),
                exit_code=0 if code is None else code,
                truncated_lines=stdout_collector.truncated_lines,
            )
        finally:
            with anyio.CancelScope(shield=True):
                await process.aclose()

    @staticmethod
    async def _pump_stdout(
        stream: ByteReceiveStream,
        collector: _StdoutCollector,
        max_line_bytes: int,
    ) -> None:
        chunk_size = max(1, min(ProcessSupport._RECEIVE_CHUNK, max_line_bytes))
        try:
            while True:
                try:
                    chunk = await stream.receive(chunk_size)
                except EndOfStream:
                    break
                collector.feed(chunk)
        finally:
            collector.flush()

    @staticmethod
    async def _pump_stderr(stream: ByteReceiveStream, collector: _StderrTail) -> None:
        while True:
            try:
                chunk = await stream.receive(ProcessSupport._RECEIVE_CHUNK)
            except EndOfStream:
                break
            collector.feed(chunk)

    @staticmethod
    async def _terminate_group(process: Process) -> None:
        pid = process.pid
        with anyio.CancelScope(shield=True):
            ProcessSupport._signal_group(pid, signal.SIGTERM)
            with anyio.move_on_after(ProcessSupport._KILL_GRACE_SECONDS):
                await process.wait()
            ProcessSupport._signal_group(pid, signal.SIGKILL)
            with anyio.move_on_after(2.0):
                await process.wait()

    @staticmethod
    def _signal_group(pid: int, sig: int) -> None:
        try:
            os.killpg(pid, sig)
        except ProcessLookupError:  # pragma: no cover — process already gone
            return
        except OSError:  # pragma: no cover — fall back to kill(pid)
            try:
                os.kill(pid, sig)
            except (ProcessLookupError, OSError):
                return
