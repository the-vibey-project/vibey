# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from pathlib import Path

from vibey.domain.claudeloop.services.backend_identity import BackendIdentity
from vibey.domain.claudeloop.services.interfaces.backend_identity_interface import (
    BackendIdentityInterface,
)
from vibey.infrastructure.claudeloop.services.interfaces.run_backend_history_interface import (
    RunBackendHistoryInterface,
)
from vibey.infrastructure.claudeloop.services.run_directory import RunDirectory
from vibey.infrastructure.claudeloop.services.rundir import Rundir


class RunBackendHistory(RunBackendHistoryInterface):
    """Which backend a Claude session last ran against, read back from the run
    meta every run records (``meta.json`` → ``backend``)."""

    def __init__(self, cwd: Path) -> None:
        self._root = Rundir.runs_root_for(cwd)

    def last_backend(self, session_id: str) -> BackendIdentityInterface | None:
        if not self._root.is_dir():
            return None
        recorded: list[tuple[str, str]] = []
        for path in self._root.iterdir():
            meta_path = path / "meta.json"
            if not meta_path.is_file():
                continue
            try:
                meta = RunDirectory(path).read_meta()
            except (OSError, ValueError, KeyError, TypeError):
                # A run directory being written right now, or one a crash left
                # half-written, says nothing about the backend; it is not a
                # reason to refuse or to allow.
                continue
            if meta.session_id == session_id and meta.backend:
                recorded.append((meta.started_at, meta.backend))
        if not recorded:
            return None
        _started_at, backend = max(recorded)
        return BackendIdentity.parse(backend)
