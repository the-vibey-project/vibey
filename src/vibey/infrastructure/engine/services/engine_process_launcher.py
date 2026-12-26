# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The engine process launcher, apart from the adapter that reads what the process writes."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import TextIO

from vibey.domain.engine.services.engine_descriptor import EngineDescriptor
from vibey.infrastructure.engine.services.interfaces.asyncio_process_spawner_interface import (
    AsyncioProcessSpawnerInterface,
)
from vibey.infrastructure.engine.services.interfaces.engine_environment_policy_interface import (
    EngineEnvironmentPolicyInterface,
)
from vibey.infrastructure.engine.services.interfaces.engine_process_launcher_interface import (
    EngineProcessLauncherInterface,
)
from vibey.infrastructure.engine.services.interfaces.executable_locator_interface import (
    ExecutableLocatorInterface,
)
from vibey.infrastructure.engine.services.interfaces.orchestrator_python_env_interface import (
    OrchestratorPythonEnvInterface,
)
from vibey.infrastructure.engine.services.interfaces.spawned_process_interface import (
    SpawnedProcessInterface,
)


class EngineProcessLauncher(EngineProcessLauncherInterface):
    """Starts one engine's processes: the probes and the session alike."""

    def __init__(
        self,
        descriptor: EngineDescriptor,
        *,
        environment: EngineEnvironmentPolicyInterface,
        env_overlay: Mapping[str, str],
        python_env: OrchestratorPythonEnvInterface,
        spawner: AsyncioProcessSpawnerInterface,
        locator: ExecutableLocatorInterface,
    ) -> None:
        self._descriptor = descriptor
        self._environment = environment
        self._env_overlay = env_overlay
        self._python_env = python_env
        self._spawner = spawner
        self._locator = locator

    def environment(self, session: Mapping[str, str] | None = None) -> dict[str, str]:
        return self._environment.environment(
            self._descriptor,
            overlay={**self._env_overlay, **(session or {})},
            python_env=self._python_env,
        ).build()

    async def spawn(
        self,
        *argv: str,
        stdout: int | TextIO,
        stderr: int | TextIO,
        cwd: Path | None = None,
        start_new_session: bool = False,
        session: Mapping[str, str] | None = None,
    ) -> SpawnedProcessInterface:
        return await self._spawner.spawn(
            argv,
            env=self.environment(session),
            stdout=stdout,
            stderr=stderr,
            cwd=cwd,
            start_new_session=start_new_session,
        )

    def resolve(self, argv: tuple[str, ...]) -> tuple[str, ...]:
        path = self._locator.which(argv[0])
        return argv if path is None else (path, *argv[1:])
