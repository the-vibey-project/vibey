# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import subprocess  # nosec B404

from vibey.infrastructure.engine.models.command_result import CommandResult
from vibey.infrastructure.engine.services.interfaces.sync_command_runner_interface import (
    SyncCommandRunnerInterface,
)


class SyncCommandRunner(SyncCommandRunnerInterface):
    def run(self, argv: tuple[str, ...], *, timeout: float) -> CommandResult:
        completed = subprocess.run(  # nosec B603 - fixed argv, never shell=True
            argv, capture_output=True, check=False, text=True, timeout=timeout
        )
        return CommandResult(completed.returncode, completed.stdout, completed.stderr)
