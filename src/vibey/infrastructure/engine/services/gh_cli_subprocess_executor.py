# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import asyncio
from collections.abc import Iterable
from pathlib import PurePath

from vibey.infrastructure.engine.models.command_result import CommandResult
from vibey.infrastructure.engine.models.gh_workflows import GhWorkflows
from vibey.infrastructure.engine.models.gh_workflows_error import GhWorkflowsError
from vibey.infrastructure.engine.services.child_environment import ChildEnvironment
from vibey.infrastructure.engine.services.interfaces.gh_cli_executor_interface import (
    GhCliExecutorInterface,
)
from vibey.infrastructure.engine.services.interfaces.gh_cli_subprocess_executor_interface import (
    GhCliSubprocessExecutorInterface,
)


class GhCliSubprocessExecutor(GhCliSubprocessExecutorInterface, GhCliExecutorInterface):
    """Runs one `gh` command with an environment built from its own declaration. Declared
    by `interfaces/gh_workflows_interface.py::GhCliExecutorInterface`."""

    __slots__ = ("_environment",)

    def __init__(self, *, env_allow: Iterable[str] = ()) -> None:
        self._environment = ChildEnvironment(
            ChildEnvironment.system_environment().extended(
                (*GhWorkflows.GH_CLI_ENV_ALLOW, *env_allow), where="gh CLI environment"
            )
        )

    @property
    def environment(self) -> ChildEnvironment:
        return self._environment

    async def execute(self, argv: tuple[str, ...]) -> CommandResult:
        if not argv or PurePath(argv[0]).name != "gh":
            raise ValueError(f"the gh executor runs gh only, not {argv[:1]!r}")
        try:
            process = await asyncio.create_subprocess_exec(
                *argv,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                env=self._environment.build(),
            )
        except FileNotFoundError as missing:
            raise GhWorkflowsError(
                "vibey -w needs the GitHub CLI (`gh`) on PATH: https://cli.github.com"
            ) from missing
        try:
            stdout, stderr = await process.communicate()
        except asyncio.CancelledError:
            process.terminate()
            await process.wait()
            raise
        return CommandResult(process.returncode or 0, stdout.decode(), stderr.decode())
