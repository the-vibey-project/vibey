# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import asyncio

from vibey.infrastructure.engine.models.command_result import CommandResult
from vibey.infrastructure.engine.services.claudeloop_local_descriptors import (
    ClaudeloopLocalDescriptors,
)
from vibey.infrastructure.engine.services.engine_environment_policy import EngineEnvironmentPolicy
from vibey.infrastructure.engine.services.interfaces.async_subprocess_executor_interface import (
    AsyncSubprocessExecutorInterface,
)
from vibey.infrastructure.engine.services.interfaces.child_environment_interface import (
    ChildEnvironmentInterface,
)


class AsyncSubprocessExecutor(AsyncSubprocessExecutorInterface):
    """Runs one bounded claudeloop DESIGN/DECOMPOSE session. Satisfies
    `infrastructure/interfaces.CommandExecutor`.

    The session runs model-chosen shell commands, so it starts from claudeloop's
    allow-listed environment (`EngineEnvironmentPolicy`), never the worker's copy --
    by default the defaults; the CLI passes the project's policy.
    """

    def __init__(
        self,
        environment: ChildEnvironmentInterface | None = None,
        *,
        detach_stdin: bool = False,
    ) -> None:
        # A session in a container is started with `-i`: left inheriting the worker's stdin
        # it would read the person's terminal. Detached, it reads nothing.
        self._stdin = asyncio.subprocess.DEVNULL if detach_stdin else None
        self._environment = (
            EngineEnvironmentPolicy().environment(ClaudeloopLocalDescriptors.CLAUDELOOP)
            if environment is None
            else environment
        )

    async def execute(self, argv: tuple[str, ...]) -> CommandResult:
        process = await asyncio.create_subprocess_exec(
            *argv,
            stdin=self._stdin,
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
