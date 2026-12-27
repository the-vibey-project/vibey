# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import os
import re
from pathlib import Path
from typing import TYPE_CHECKING

from vibey.infrastructure.claudeloop.services.interfaces.rundir_interface import RundirInterface

if TYPE_CHECKING:
    from vibey.infrastructure.claudeloop.services.run_directory import RunDirectory


class Rundir(RundirInterface):
    """Per-run control directory layout under `.claudeloop/runs/<run_id>/`."""

    RUN_ID_PATTERN = re.compile(r"\A[A-Za-z0-9][A-Za-z0-9._-]{0,127}\Z")

    @staticmethod
    def validate_run_id(run_id: str) -> str:
        """Reject run ids that would escape or hide inside ``runs/``.

        A caller-supplied run id becomes a path segment, so ``../..`` or an
        absolute path would write outside the runs root. Leading dots are refused
        too, so a run can never be created hidden.
        """
        candidate = run_id.strip()
        if not Rundir.RUN_ID_PATTERN.match(candidate):
            raise ValueError(
                f"invalid run id {run_id!r}: must be 1-128 characters of "
                "letters, digits, '.', '_' or '-', and start with a letter or digit"
            )
        return candidate

    @staticmethod
    def runs_root_for(cwd: Path) -> Path:
        return cwd / ".claudeloop" / "runs"

    @staticmethod
    def list_run_directories(cwd: Path) -> list[RunDirectory]:
        from vibey.infrastructure.claudeloop.services.run_directory import RunDirectory

        root = Rundir.runs_root_for(cwd)
        if not root.is_dir():
            return []
        dirs = [RunDirectory.open_existing(p) for p in sorted(root.iterdir()) if p.is_dir()]
        return dirs

    @staticmethod
    def _pid_alive(pid: int) -> bool:
        if pid <= 0:
            return False
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return False
        except PermissionError:  # pragma: no cover - process exists but not ours
            return True
        return True

    @staticmethod
    def resolve_run_directory(cwd: Path, run_id: str | None = None) -> RunDirectory:
        """Resolve an explicit run id, else the most recent active (live pid) run."""
        from vibey.infrastructure.claudeloop.services.run_directory import RunDirectory

        if run_id is not None:
            path = Rundir.runs_root_for(cwd) / run_id
            return RunDirectory.open_existing(path)

        candidates = Rundir.list_run_directories(cwd)
        for directory in reversed(candidates):
            meta = directory.read_meta()
            if meta.status == "active" and Rundir._pid_alive(meta.pid):
                return directory
        if candidates:
            return candidates[-1]
        raise FileNotFoundError("no claudeloop runs found under .claudeloop/runs/")
