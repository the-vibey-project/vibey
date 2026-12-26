# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Runs one git command in a directory."""

from __future__ import annotations

import subprocess
from collections.abc import Sequence
from pathlib import Path
from typing import Protocol, runtime_checkable


@runtime_checkable
class SubprocessGitRunnerInterface(Protocol):
    def run(self, args: Sequence[str], *, cwd: Path) -> subprocess.CompletedProcess[str]:
        """Run `git *args` in `cwd`; a non-zero exit is returned, never raised."""
        ...
