# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Starting and running the driver failover's processes (ADR-0070).

`spawn` detaches: a new session, stdin closed, output appended to a log under
`<worktree>/.vibey/driver/`, and it returns at once -- a hook never waits on the engine
it starts. `run` waits, with a timeout; a missing binary is exit 127 and a timeout
exit 124, the shell's own conventions, so the caller records a failure rather than
crashing on one.
"""

from __future__ import annotations

import subprocess  # nosec B404 -- argv lists from [failover] settings, no shell
from collections.abc import Sequence
from pathlib import Path
from typing import Final

from vibey.application.engine.contracts.process_result import ProcessResult
from vibey.infrastructure.engine.services.interfaces.child_environment_interface import (
    ChildEnvironmentInterface,
)
from vibey.infrastructure.engine.services.interfaces.subprocess_port_interface import (
    SubprocessPortInterface,
)
from vibey.infrastructure.engine.services.local_driver_workspace import LocalDriverWorkspace


class SubprocessPort(SubprocessPortInterface):
    """Declared by `interfaces/processes_interface.py`; satisfies `ProcessPort`.

    With an `environment`, every child starts with exactly what it builds and nothing else of
    this process's -- the project worker's probe, which must not carry vibey's DSN or the worker's
    tokens. Without one (the driver, which runs as the operator in their own worktree) the child
    inherits as before."""

    MISSING_BINARY_EXIT: Final = 127

    TIMEOUT_EXIT: Final = 124

    def __init__(self, environment: ChildEnvironmentInterface | None = None) -> None:
        self._environment = environment

    def _env(self) -> dict[str, str] | None:
        return None if self._environment is None else self._environment.build()

    def spawn(self, argv: Sequence[str], *, cwd: str) -> None:
        log_dir = Path(cwd) / LocalDriverWorkspace.DRIVER_DIR
        log_dir.mkdir(parents=True, exist_ok=True)
        with (log_dir / "processes.log").open("ab") as log:
            subprocess.Popen(  # nosec B603 -- argv from the operator's own settings
                list(argv),
                cwd=cwd,
                stdin=subprocess.DEVNULL,
                stdout=log,
                stderr=subprocess.STDOUT,
                start_new_session=True,
                env=self._env(),
            )

    def run(self, argv: Sequence[str], *, cwd: str, timeout: float) -> ProcessResult:
        try:
            done = subprocess.run(  # nosec B603 -- argv from the operator's own settings
                list(argv),
                cwd=cwd,
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                timeout=timeout,
                check=False,
                env=self._env(),
            )
        except FileNotFoundError:
            return ProcessResult(exit_code=SubprocessPort.MISSING_BINARY_EXIT, stdout="")
        except subprocess.TimeoutExpired:
            return ProcessResult(exit_code=SubprocessPort.TIMEOUT_EXIT, stdout="")
        return ProcessResult(exit_code=done.returncode, stdout=done.stdout)
