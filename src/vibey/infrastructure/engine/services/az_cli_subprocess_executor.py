# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import asyncio
from collections.abc import Iterable
from pathlib import PurePath

from vibey.infrastructure.engine.models.az_cli import AzCli
from vibey.infrastructure.engine.models.command_result import CommandResult
from vibey.infrastructure.engine.services.child_environment import ChildEnvironment
from vibey.infrastructure.engine.services.interfaces.az_cli_subprocess_executor_interface import (
    AzCliSubprocessExecutorInterface,
)


class AzCliSubprocessExecutor(AzCliSubprocessExecutorInterface):
    """Runs one `az` command, with an environment built from its own declaration and
    never copied from the worker's. Satisfies `infrastructure/interfaces.CommandExecutor`;
    declared by `interfaces/az_cli_interface.py`.

    It used to share vibey's git executor, which then copied the worker's environment
    minus `GIT_*` -- `VIBEY_PG_URL` included -- into a CLI that loads extensions.
    """

    __slots__ = ("_environment",)

    def __init__(self, *, env_allow: Iterable[str] = ()) -> None:
        self._environment = ChildEnvironment(
            ChildEnvironment.system_environment().extended(
                (*AzCli.AZ_CLI_ENV_ALLOW, *env_allow), where="az CLI environment"
            )
        )

    @property
    def environment(self) -> ChildEnvironment:
        return self._environment

    async def execute(self, argv: tuple[str, ...]) -> CommandResult:
        if not argv or PurePath(argv[0]).name != "az":
            raise ValueError(f"the az executor runs az only, not {argv[:1]!r}")
        process = await asyncio.create_subprocess_exec(
            *argv,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            env=self._environment.build(),
        )
        try:
            stdout, stderr = await process.communicate()
        except asyncio.CancelledError:
            process.terminate()
            await process.wait()
            raise
        return CommandResult(process.returncode or 0, stdout.decode(), stderr.decode())
