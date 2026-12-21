# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import subprocess  # nosec B404 - fixed argv, never shell=True
from collections.abc import Callable, Sequence

from vibey.infrastructure.engine.controllers.interfaces.subprocess_vibey_runner_interface import (
    SubprocessVibeyRunnerInterface,
)
from vibey.infrastructure.engine.controllers.lifecycle import Lifecycle
from vibey.infrastructure.engine.models.hub_command_result import HubCommandResult
from vibey.infrastructure.engine.services.worker_launcher import WorkerLauncher


class SubprocessVibeyRunner(SubprocessVibeyRunnerInterface):
    """`VibeyCommandRunnerInterface` through the `vibey` this process is running as."""

    def __init__(
        self,
        *,
        executable: str | None = None,
        run: Callable[..., subprocess.CompletedProcess[str]] = subprocess.run,
    ) -> None:
        self._executable = (
            executable if executable is not None else WorkerLauncher.default_executable()
        )
        self._run = run

    def run(self, args: Sequence[str]) -> HubCommandResult:
        try:
            done = self._run(
                [self._executable, *args],  # nosec B603 - fixed argv, never shell=True
                capture_output=True,
                text=True,
                check=False,
                timeout=Lifecycle.COMMAND_SECONDS,
            )
        except subprocess.TimeoutExpired:
            return HubCommandResult(
                124, "", f"vibey {args[0]} took longer than {Lifecycle.COMMAND_SECONDS:.0f}s"
            )
        except OSError as exc:
            return HubCommandResult(127, "", f"vibey could not be run: {exc}")
        return HubCommandResult(done.returncode, done.stdout, done.stderr)
