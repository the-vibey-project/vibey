# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from pathlib import Path

from vibey.domain.claudeloop.services.backend_identity import BackendIdentity
from vibey.domain.claudeloop.services.interfaces.backend_identity_interface import (
    BackendIdentityInterface,
)
from vibey.infrastructure.claudeloop.models.run_meta import RunMeta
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
        recorded = [
            (meta.started_at, meta.backend) for meta in self._runs_of(session_id) if meta.backend
        ]
        if not recorded:
            return None
        _started_at, backend = max(recorded)
        return BackendIdentity.parse(backend)

    def asked_strict_mcp(self, session_id: str) -> bool:
        """Whether any run of this session was started with ``--strict-mcp``."""
        return any(meta.strict_mcp for meta in self._runs_of(session_id))

    def asked_confine_writes(self, session_id: str) -> bool:
        """Whether any run of this session was started with ``--confine-writes``."""
        return any(meta.confine_writes for meta in self._runs_of(session_id))

    def _runs_of(self, session_id: str) -> list[RunMeta]:
        if not self._root.is_dir():
            return []
        runs: list[RunMeta] = []
        for path in self._root.iterdir():
            meta_path = path / "meta.json"
            if not meta_path.is_file():
                continue
            try:
                meta = RunDirectory(path).read_meta()
            except (OSError, ValueError, KeyError, TypeError):
                # A run directory being written right now, or one a crash left
                # half-written, says nothing about the session; it is not a
                # reason to refuse or to allow.
                continue
            if meta.session_id == session_id:
                runs.append(meta)
        return runs
