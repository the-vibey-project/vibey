# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""Start a run's instance in its own session, so the requester's death never ends the run
(sub-doctrine 8.e, ADR-0045 sections 3 and 11, issue #458)."""

import os
import subprocess  # nosec B404
from collections.abc import Mapping
from pathlib import Path

from vibey.infrastructure.engine.services.interfaces.supervisor_spawner_interface import (
    SupervisorSpawnerInterface,
)


class SupervisorSpawner(SupervisorSpawnerInterface):
    """`argv_prefix` is this interpreter and a fixed module; the request file follows it.

    The child's output is appended to a 0o600 log, and it is never waited on.
    """

    def __init__(self, *, argv_prefix: tuple[str, ...]) -> None:
        self._argv_prefix = argv_prefix
        # Held so a child that is still running is not collected while the requester waits.
        self._children: list[subprocess.Popen[bytes]] = []

    async def spawn(
        self,
        *,
        request_file: Path,
        config_path: Path | None,
        log_path: Path,
        env: Mapping[str, str],
        cwd: Path,
    ) -> int:
        # The child starts in `cwd`, so both paths must not depend on where it was asked from.
        argv = (*self._argv_prefix, str(request_file.absolute()))
        if config_path is not None:
            argv = (*argv, "--config", str(config_path.absolute()))
        fd = os.open(log_path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
        try:
            # The argv is this interpreter plus a fixed module, never a shell.
            child = subprocess.Popen(  # nosec B603
                argv,
                stdin=subprocess.DEVNULL,
                stdout=fd,
                stderr=subprocess.STDOUT,
                env=dict(env),
                cwd=str(cwd),
                start_new_session=True,
                close_fds=True,
            )
        finally:
            os.close(fd)
        self._children.append(child)
        return child.pid
