# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""One command, in a working directory, environment and process group vibey controls."""

from __future__ import annotations

import asyncio
from pathlib import Path

from vibey.infrastructure.engine.models.command_result import CommandResult
from vibey.infrastructure.engine.services.interfaces.child_environment_interface import (
    ChildEnvironmentInterface,
)
from vibey.infrastructure.engine.services.interfaces.contained_command_executor_interface import (
    ContainedCommandExecutorInterface,
)
from vibey.infrastructure.engine.services.interfaces.process_reaper_interface import (
    ProcessReaperInterface,
)


class ContainedCommandExecutor(ContainedCommandExecutorInterface):
    """Runs a child with the given environment, never a copy of the worker's, from `workdir`,
    never the worker's working directory, and within `timeout_seconds`."""

    def __init__(
        self,
        *,
        workdir: Path,
        environment: ChildEnvironmentInterface,
        timeout_seconds: float,
        reaper: ProcessReaperInterface,
    ) -> None:
        self._workdir = workdir
        self._environment = environment
        self._timeout_seconds = timeout_seconds
        self._reaper = reaper

    async def execute(self, argv: tuple[str, ...]) -> CommandResult:
        # The child leads a process group of its own, so the kill below reaches anything
        # it started. The reap is bounded too. Killing the child alone and then waiting
        # with no bound meant waiting as long as any descendant held the pipes (#283).
        self._workdir.mkdir(parents=True, exist_ok=True)
        process = await asyncio.create_subprocess_exec(
            *argv,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            cwd=self._workdir,
            env=self._environment.build(),
            start_new_session=True,
        )
        try:
            stdout, stderr = await asyncio.wait_for(
                process.communicate(), timeout=self._timeout_seconds
            )
        except BaseException:
            await self._reaper.kill_and_reap(process)
            raise
        return CommandResult(
            process.returncode or 0,
            stdout.decode(errors="replace"),
            stderr.decode(errors="replace"),
        )
