# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Runs a command with exactly the declared AWS credentials (#493, SD-01 section 2)."""

from __future__ import annotations

import asyncio
import os
from collections.abc import Mapping

from vibey.infrastructure.engine.models.command_result import CommandResult
from vibey.infrastructure.engine.services.interfaces.aws_credential_source_interface import (
    AwsCredentialSourceInterface,
)
from vibey.infrastructure.engine.services.interfaces.aws_credentialed_executor_interface import (
    AwsCredentialedExecutorInterface,
)


class AwsCredentialedExecutor(AwsCredentialedExecutorInterface):
    """Every ambient `AWS_*` variable is dropped, then the source's credentials are laid on.

    So a command acts with the credentials in play by declaration, never with whatever
    profile or key the worker's own environment happens to hold. `environ` is the base;
    `None` means `os.environ`, read at each call.
    """

    def __init__(
        self,
        credentials: AwsCredentialSourceInterface,
        *,
        environ: Mapping[str, str] | None = None,
    ) -> None:
        self._credentials = credentials
        self._environ = environ

    async def execute(self, argv: tuple[str, ...]) -> CommandResult:
        overlay = await self._credentials.environment()
        base = os.environ if self._environ is None else self._environ
        env = {name: value for name, value in base.items() if not name.startswith("AWS_")}
        process = await asyncio.create_subprocess_exec(
            *argv,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            env={**env, **overlay},
        )
        try:
            stdout, stderr = await process.communicate()
        except asyncio.CancelledError:
            process.terminate()
            await process.wait()
            raise
        return CommandResult(process.returncode or 0, stdout.decode(), stderr.decode())
