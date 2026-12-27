# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Publishes each new complete line of a run's `events.jsonl` as a RunProgress, in order,
with `seq` from 1 (ADR-0046 §3)."""

from __future__ import annotations

import asyncio
import contextlib
from collections.abc import Awaitable, Callable
from pathlib import Path
from uuid import UUID

from vibey.domain.engine.models.run_progress import RunProgress
from vibey.infrastructure.engine.services.interfaces.progress_pump_interface import (
    ProgressPumpInterface,
)


class ProgressPump(ProgressPumpInterface):
    """Tails one file by byte offset; a partial last line waits for its newline."""

    def __init__(
        self,
        *,
        path: Path,
        publish: Callable[[RunProgress], Awaitable[None]],
        run_id: UUID,
        interval_seconds: float,
    ) -> None:
        self._path = path
        self._publish = publish
        self._run_id = run_id
        self._interval = interval_seconds
        self._offset = 0
        self._seq = 0
        self._pending = b""

    async def pump_once(self) -> None:
        try:
            with self._path.open("rb") as handle:
                handle.seek(self._offset)
                chunk = handle.read()
        except FileNotFoundError:
            return
        self._offset += len(chunk)
        *lines, self._pending = (self._pending + chunk).split(b"\n")
        for line in lines:
            self._seq += 1
            await self._publish(
                RunProgress(
                    run_id=self._run_id,
                    seq=self._seq,
                    line=line.decode("utf-8", errors="replace"),
                )
            )

    async def run(self, stop: asyncio.Event) -> None:
        while not stop.is_set():
            await self.pump_once()
            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(stop.wait(), timeout=self._interval)
        await self.pump_once()
