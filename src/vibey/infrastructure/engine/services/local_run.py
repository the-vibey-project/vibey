# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A run a loop started (ADR-0046 §3).

One task owns the process's end, so a captured pipe is always drained. A run that writes
to files has no pipes to drain (undrained pipes deadlock a long run, PR #299).
"""

from __future__ import annotations

import asyncio
import json
from collections.abc import Awaitable, Callable
from contextlib import suppress
from pathlib import Path
from typing import TextIO

from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.run_control_command import RunControlCommand
from vibey.infrastructure.engine.services.interfaces.local_run_interface import LocalRunInterface
from vibey.infrastructure.engine.services.interfaces.process_reaper_interface import (
    ProcessReaperInterface,
)
from vibey.infrastructure.engine.services.interfaces.spawned_process_interface import (
    SpawnedProcessInterface,
)
from vibey.infrastructure.engine.services.interfaces.worktree_files_interface import (
    WorktreeFilesInterface,
)
from vibey.infrastructure.engine.services.run_inbox import RunInbox


class LocalRun(LocalRunInterface):
    """One subprocess, its output and its inbox."""

    OUTPUT_CAP_BYTES = 64 * 1024

    def __init__(
        self,
        *,
        process: SpawnedProcessInterface,
        engine_id: EngineId,
        run_dir: Path | None,
        reaper: ProcessReaperInterface,
        worktree_files: WorktreeFilesInterface,
        output_files: tuple[TextIO, TextIO] | None,
        on_release: Callable[[], Awaitable[None]] | None = None,
    ) -> None:
        self._process = process
        self._engine_id = engine_id
        self._run_dir = run_dir
        self._reaper = reaper
        self._worktree_files = worktree_files
        self._files = output_files
        self._on_release = on_release
        self._capture = output_files is None
        self._exited: asyncio.Task[tuple[bytes, bytes]] = asyncio.create_task(self._settle())

    @property
    def pid(self) -> int:
        return self._process.pid

    @property
    def run_dir(self) -> Path | None:
        return self._run_dir

    async def wait(self, timeout: float | None) -> int | None:
        try:
            await asyncio.wait_for(asyncio.shield(self._exited), timeout)
        except TimeoutError:
            return None
        self._close_files()
        return self._process.returncode

    async def stop(self, grace_seconds: float) -> None:
        if self._run_dir is not None:
            self._inbox(self._run_dir).write_stop()
        if await self.wait(grace_seconds) is None:
            await self._reaper.kill_and_reap(self._process)
            await self.wait(self._reaper.grace_seconds)
        self._close_files()

    async def release(self) -> None:
        """Remove what the run was isolated in, if anything. Safe to call twice."""
        release, self._on_release = self._on_release, None
        if release is not None:
            # A container already gone is what was wanted.
            with suppress(Exception):
                await release()

    def control(self, command: RunControlCommand, text: str | None) -> bool:
        if self._run_dir is None:
            return False
        if command is RunControlCommand.STOP:
            self._inbox(self._run_dir).write_stop()
        elif command in (RunControlCommand.PROMPT_NOW, RunControlCommand.PROMPT_AT_BREAK):
            now = command is RunControlCommand.PROMPT_NOW
            self._inbox(self._run_dir).write_prompt(text or "", now=now)
        else:
            # SUPERSEDE is not a per-run command, and no runner reads a wind-down file.
            return False
        return True

    def output(self) -> tuple[str | None, str | None]:
        if not (self._capture and self._exited.done()):
            return (None, None)
        stdout, stderr = self._exited.result()
        return (self._tail(stdout), self._tail(stderr))

    def meta_status(self) -> str | None:
        if self._run_dir is None:
            return None
        try:
            text = self._worktree_files.read_text(self._run_dir / "meta.json")
            meta = None if text is None else json.loads(text)
        except (OSError, ValueError):
            return None
        status = meta.get("status") if isinstance(meta, dict) else None
        return status if isinstance(status, str) else None

    async def _settle(self) -> tuple[bytes, bytes]:
        if self._capture:
            return await self._process.communicate()
        await self._process.wait()
        return (b"", b"")

    def _inbox(self, run_dir: Path) -> RunInbox:
        return RunInbox(run_dir, files=self._worktree_files, engine_id=self._engine_id)

    def _tail(self, data: bytes) -> str:
        return data[-self.OUTPUT_CAP_BYTES :].decode("utf-8", errors="replace")

    def _close_files(self) -> None:
        files, self._files = self._files, None
        for handle in files or ():
            handle.close()
