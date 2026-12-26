# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The production git runner."""

from __future__ import annotations

import subprocess
from collections.abc import Sequence
from pathlib import Path

from vibey.infrastructure.gh.services.interfaces.subprocess_git_runner_interface import (
    SubprocessGitRunnerInterface,
)


class SubprocessGitRunner(SubprocessGitRunnerInterface):
    def run(self, args: Sequence[str], *, cwd: Path) -> subprocess.CompletedProcess[str]:
        return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, check=False)
