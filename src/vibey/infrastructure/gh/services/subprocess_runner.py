# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import os
import subprocess  # nosec B404 - fixed argv, shell disabled
from collections.abc import Mapping, Sequence
from pathlib import Path

from vibey.infrastructure.gh.models.command_result import CommandResult
from vibey.infrastructure.gh.services.interfaces.command_runner_interface import (
    CommandRunnerInterface,
)
from vibey.infrastructure.gh.services.interfaces.subprocess_runner_interface import (
    SubprocessRunnerInterface,
)


class SubprocessRunner(SubprocessRunnerInterface, CommandRunnerInterface):
    """Runs a fixed argv with the shell disabled."""

    def run(
        self, argv: Sequence[str], cwd: Path, env: Mapping[str, str] | None = None
    ) -> CommandResult:
        try:
            done = subprocess.run(  # nosec B603 - fixed argv, shell disabled
                list(argv),
                cwd=cwd,
                env={**os.environ, **(env or {})},
                capture_output=True,
                text=True,
                check=False,
            )
        except OSError as exc:
            return CommandResult(127, "", str(exc))
        return CommandResult(done.returncode, done.stdout, done.stderr)
