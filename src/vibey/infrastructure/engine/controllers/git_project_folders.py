# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import subprocess  # nosec B404 - fixed argv, never shell=True
from collections.abc import Callable
from pathlib import Path

from vibey.infrastructure.engine.controllers.interfaces.git_project_folders_interface import (
    GitProjectFoldersInterface,
)


class GitProjectFolders(GitProjectFoldersInterface):
    """`ProjectFoldersInterface` with git: a folder, a repository, and one empty commit so a
    worktree can be taken from it."""

    def __init__(
        self, *, run: Callable[..., subprocess.CompletedProcess[str]] = subprocess.run
    ) -> None:
        self._run = run

    def make(self, path: Path) -> None:
        path.mkdir(parents=True, exist_ok=False)
        for args in (
            ["init", "-q", "-b", "main"],
            [
                "-c",
                "user.name=vibey",
                "-c",
                "user.email=vibey@localhost",
                "commit",
                "-q",
                "--allow-empty",
                "-m",
                f"chore: start {path.name}",
            ],
        ):
            done = self._run(
                ["git", "-C", str(path), *args],  # nosec B603 B607 - fixed argv
                capture_output=True,
                text=True,
                check=False,
            )
            if done.returncode != 0:
                raise OSError(f"git {args[0]} failed: {done.stderr.strip()}")
