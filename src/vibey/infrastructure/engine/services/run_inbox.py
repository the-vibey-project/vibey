# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The commands written into a running loop's inbox."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

from vibey.domain.engine.models.engine_id import EngineId
from vibey.infrastructure.engine.services.interfaces.run_inbox_interface import (
    RunInboxInterface,
)
from vibey.infrastructure.engine.services.interfaces.worktree_files_interface import (
    WorktreeFilesInterface,
)


class RunInbox(RunInboxInterface):
    """Writes each command in the shape the engine's runner polls for."""

    def __init__(
        self, run_dir: Path, *, files: WorktreeFilesInterface, engine_id: EngineId
    ) -> None:
        self._run_dir = run_dir
        self._files = files
        self._engine_id = engine_id

    def write_prompt(self, text: str, *, now: bool) -> Path:
        command = "prompt-now" if now else "prompt-at-break"
        path = self._run_dir / "inbox" / f"{self._stamp()}-{command}.json"
        self._files.write_text(path, json.dumps({"command": command, "text": text}))
        return path

    def write_stop(self) -> Path:
        # The control shape consumed by the selected runner.  The old generic
        # ``*-stop.json`` file was invisible to every real runner: paid loops poll
        # ``*.cmd.json`` and the sovereign runner polls ``control/inbox/*.json``.
        if self._engine_id in {EngineId.GPTOSSLOOP, EngineId.QWENLOOP}:
            inbox = self._run_dir / "control" / "inbox"
            suffix = ".json"
            payload = {"type": "stop"}
        elif self._engine_id is EngineId.CODEXLOOP:
            inbox = self._run_dir / "inbox"
            suffix = ".json"
            payload = {"kind": "stop"}
        else:
            inbox = self._run_dir / "inbox"
            suffix = ".cmd.json"
            payload = {"type": "stop"}
        path = inbox / f"{self._stamp()}-stop{suffix}"
        self._files.write_text(path, json.dumps(payload) + "\n")
        return path

    @staticmethod
    def _stamp() -> str:
        return datetime.now(UTC).strftime("%Y%m%dT%H%M%S%f")
