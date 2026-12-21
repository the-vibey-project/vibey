# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import shutil
import subprocess  # nosec B404

from vibey.infrastructure.engine.models.host_packages_command_result import (
    HostPackagesCommandResult,
)
from vibey.infrastructure.engine.services.interfaces.subprocess_command_executor_interface import (
    SubprocessCommandExecutorInterface,
)


class SubprocessCommandExecutor(SubprocessCommandExecutorInterface):
    def run(self, argv: tuple[str, ...], *, timeout: float = 600.0) -> HostPackagesCommandResult:
        try:
            result = subprocess.run(
                argv, capture_output=True, text=True, check=False, timeout=timeout
            )  # nosec B603
        except FileNotFoundError as exc:
            return HostPackagesCommandResult(127, stderr=str(exc))
        except subprocess.TimeoutExpired as exc:
            return HostPackagesCommandResult(124, stderr=str(exc))
        except OSError as exc:
            return HostPackagesCommandResult(1, stderr=str(exc))
        return HostPackagesCommandResult(result.returncode, result.stdout, result.stderr)

    def which(self, name: str) -> str | None:
        return shutil.which(name)
