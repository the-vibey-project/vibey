# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A scripted git runner for the vibey-gh services."""

from __future__ import annotations

import subprocess
from collections.abc import Callable, Sequence
from pathlib import Path

from vibey.infrastructure.gh.services.interfaces.subprocess_git_runner_interface import (
    SubprocessGitRunnerInterface,
)


class ScriptedGitRunner(SubprocessGitRunnerInterface):
    """`respond` is given the full argv (`["git", ...]`) and answers it. Without one every
    command succeeds with no output. `calls` records each argv with its directory."""

    def __init__(
        self, respond: Callable[[list[str]], subprocess.CompletedProcess[str]] | None = None
    ) -> None:
        self._respond = respond
        self.calls: list[tuple[list[str], Path]] = []

    def run(self, args: Sequence[str], *, cwd: Path) -> subprocess.CompletedProcess[str]:
        argv = ["git", *args]
        self.calls.append((argv, cwd))
        if self._respond is None:
            return subprocess.CompletedProcess(argv, 0, "", "")
        return self._respond(argv)
