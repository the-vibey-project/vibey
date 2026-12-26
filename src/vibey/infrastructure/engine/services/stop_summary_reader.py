# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The summary a runner leaves when it is stopped."""

from __future__ import annotations

import asyncio
import time
from pathlib import Path

from vibey.infrastructure.engine.services.interfaces.stop_summary_reader_interface import (
    StopSummaryReaderInterface,
)
from vibey.infrastructure.engine.services.interfaces.worktree_files_interface import (
    WorktreeFilesInterface,
)


class StopSummaryReader(StopSummaryReaderInterface):
    """Waits a bounded time for `stop-summary.md` and reads it."""

    def __init__(
        self, done_marker: str, *, files: WorktreeFilesInterface, wait_seconds: float
    ) -> None:
        self._done_marker = done_marker
        self._files = files
        self._wait_seconds = wait_seconds

    async def read(self, run_dir: Path) -> tuple[str, bool]:
        path = run_dir / "stop-summary.md"
        deadline = time.monotonic() + self._wait_seconds
        while time.monotonic() < deadline and (self._files.size(path) or 0) <= 0:
            await asyncio.sleep(min(0.5, self._wait_seconds))
        text = self._files.read_text(path)
        if text is None:
            return "", False
        return text, self._done_marker in text
