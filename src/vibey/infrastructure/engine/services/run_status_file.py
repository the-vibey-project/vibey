# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The status a run directory's `meta.json` carries."""

from __future__ import annotations

import json
from pathlib import Path

from vibey.infrastructure.engine.services.interfaces.run_status_file_interface import (
    RunStatusFileInterface,
)
from vibey.infrastructure.engine.services.interfaces.worktree_files_interface import (
    WorktreeFilesInterface,
)


class RunStatusFile(RunStatusFileInterface):
    def __init__(self, files: WorktreeFilesInterface) -> None:
        self._files = files

    def read(self, run_dir: Path) -> str | None:
        """None when there is no status to read; never raises for what a run left behind."""
        try:
            meta = json.loads(self._files.read_text(run_dir / "meta.json") or "")
        except (OSError, ValueError):
            return None
        status = meta.get("status") if isinstance(meta, dict) else None
        return status if isinstance(status, str) else None
