# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

import asyncio
import tempfile
from collections.abc import Iterable
from pathlib import PurePath

from vibey.infrastructure.engine.models.command_result import CommandResult
from vibey.infrastructure.engine.models.open_stack_cli import OpenStackCli
from vibey.infrastructure.engine.services.child_environment import ChildEnvironment
from vibey.infrastructure.engine.services.interfaces.open_stack_cli_subprocess_executor_interface import (
    OpenStackCliSubprocessExecutorInterface,
)


class OpenStackCliSubprocessExecutor(OpenStackCliSubprocessExecutorInterface):
    """Runs one `openstack` command, with an environment built from its own declaration and
    never copied from the worker's (`VIBEY_PG_URL` stays with the worker)."""

    __slots__ = ("_environment",)

    def __init__(self, *, env_allow: Iterable[str] = ()) -> None:
        self._environment = ChildEnvironment(
            ChildEnvironment.system_environment().extended(
                (*OpenStackCli.OPENSTACK_CLI_ENV_ALLOW, *env_allow),
                where="openstack CLI environment",
            )
        )

    @property
    def environment(self) -> ChildEnvironment:
        return self._environment

    async def execute(self, argv: tuple[str, ...]) -> CommandResult:
        if not argv or PurePath(argv[0]).name != "openstack":
            raise ValueError(f"the openstack executor runs openstack only, not {argv[:1]!r}")
        # `openstack` reads clouds.yaml and secure.yaml from its working directory before the
        # operator's own, so it gets an empty private one, never wherever the worker stands.
        with tempfile.TemporaryDirectory(prefix="vibey-openstack-") as directory:
            process = await asyncio.create_subprocess_exec(
                *argv,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                env=self._environment.build(),
                cwd=directory,
            )
            try:
                stdout, stderr = await process.communicate()
            except asyncio.CancelledError:
                process.terminate()
                await process.wait()
                raise
            return CommandResult(process.returncode or 0, stdout.decode(), stderr.decode())
