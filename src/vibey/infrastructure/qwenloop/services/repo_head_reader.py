# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The commit a bench ran against."""

from __future__ import annotations

import subprocess  # nosec B404
from collections.abc import Callable
from pathlib import Path

from vibey.infrastructure.qwenloop.services.interfaces.repo_head_reader_interface import (
    RepoHeadReaderInterface,
)


class RepoHeadReader(RepoHeadReaderInterface):
    def __init__(
        self, runner: Callable[..., subprocess.CompletedProcess[str]] = subprocess.run
    ) -> None:
        self._runner = runner

    def read(self, repo: Path) -> str:
        """`git rev-parse HEAD`; `ValueError` when `repo` has no commit to name."""
        done = self._runner(
            ["git", "-C", str(repo), "rev-parse", "HEAD"],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
        if done.returncode != 0:
            raise ValueError(f"no commit to record in {repo}: {done.stderr.strip()}")
        return done.stdout.strip()
