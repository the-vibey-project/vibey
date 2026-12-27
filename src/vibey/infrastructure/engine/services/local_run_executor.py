# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""ADR-0046 §3's run executor.

It runs only the binaries of its own loop's adapters, only under the loop's root, with an
environment built from the loop's configuration -- never from a message (*Security impact*).

A session never gets the service's own environment. It gets what a session a worker spawns
gets (`EngineEnvironmentPolicy`: the system basics and its adapter's declared names), the test
harness route, and, because no run request carries a web grant, `VIBEY_WEB_STATE=none:not-given`.
"""

from __future__ import annotations

import asyncio
from collections.abc import Mapping
from pathlib import Path
from typing import TextIO

from vibey.domain.engine.contracts.run_request import RunRequest
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.run_purpose import RunPurpose
from vibey.domain.engine.services.interfaces.run_args_policy_interface import (
    RunArgsPolicyInterface,
)
from vibey.infrastructure.engine.services.child_environment import ChildEnvironment
from vibey.infrastructure.engine.services.claudeloop_local_descriptors import (
    ClaudeloopLocalDescriptors,
)
from vibey.infrastructure.engine.services.engine_environment_policy import EngineEnvironmentPolicy
from vibey.infrastructure.engine.services.interfaces.asyncio_process_spawner_interface import (
    AsyncioProcessSpawnerInterface,
)
from vibey.infrastructure.engine.services.interfaces.engine_environment_policy_interface import (
    EngineEnvironmentPolicyInterface,
)
from vibey.infrastructure.engine.services.interfaces.executable_locator_interface import (
    ExecutableLocatorInterface,
)
from vibey.infrastructure.engine.services.interfaces.local_run_executor_interface import (
    LocalRunExecutorInterface,
)
from vibey.infrastructure.engine.services.interfaces.orchestrator_python_env_interface import (
    OrchestratorPythonEnvInterface,
)
from vibey.infrastructure.engine.services.interfaces.process_reaper_interface import (
    ProcessReaperInterface,
)
from vibey.infrastructure.engine.services.interfaces.worktree_files_interface import (
    WorktreeFilesInterface,
)
from vibey.infrastructure.engine.services.local_run import LocalRun
from vibey.infrastructure.engine.services.orchestrator_python_env import OrchestratorPythonEnv
from vibey.infrastructure.engine.services.plain_files import PlainFiles
from vibey.infrastructure.engine.services.session_web_overlay import SessionWebOverlay


class LocalRunExecutor(LocalRunExecutorInterface):
    """Spawns the adapter named by a request's engine id."""

    def __init__(
        self,
        *,
        binaries: Mapping[EngineId, str],
        root: Path,
        policy: RunArgsPolicyInterface,
        spawner: AsyncioProcessSpawnerInterface,
        locator: ExecutableLocatorInterface,
        reaper: ProcessReaperInterface,
        base_environ: Mapping[str, str],
        python_env: OrchestratorPythonEnvInterface | None = None,
        worktree_files: WorktreeFilesInterface | None = None,
        environment: EngineEnvironmentPolicyInterface | None = None,
    ) -> None:
        self._binaries: dict[str, str] = {str(k): v for k, v in binaries.items()}
        self._root = root
        self._policy = policy
        self._spawner = spawner
        self._locator = locator
        self._reaper = reaper
        self._base_environ = dict(base_environ)
        self._python_env = python_env or OrchestratorPythonEnv(self._base_environ)
        self._worktree_files = worktree_files or PlainFiles()
        self._environment = environment or EngineEnvironmentPolicy()
        self._descriptors = {
            str(d.engine_id): d for d in ClaudeloopLocalDescriptors.all_descriptors()
        }

    def reason_to_reject(self, request: RunRequest) -> str | None:
        if request.engine_id not in self._binaries:
            return f"engine {request.engine_id} is not an adapter of this loop"
        reason = self._policy.reason_to_reject(request, root=str(self._root))
        if reason is not None:
            return reason
        # The policy judges the path's shape; a symlink is only seen by resolving it.
        cwd = Path(request.cwd).resolve()
        if not cwd.is_relative_to(self._root.resolve()):
            return f"cwd {request.cwd} is outside the loop root {self._root}"
        if request.run_dir is not None and not (cwd / request.run_dir).resolve().is_relative_to(
            cwd
        ):
            return f"run_dir {request.run_dir} is outside cwd {request.cwd}"
        return None

    async def start(self, request: RunRequest, *, env_overlay: Mapping[str, str]) -> LocalRun:
        binary = self._binaries[request.engine_id]
        argv = (self._locator.which(binary) or binary, *request.args)
        # The harness route is vibey's own, so no allow-list admits it: it is laid over.
        routing = {
            name: self._base_environ[name]
            for name in ChildEnvironment.HARNESS_ROUTING_VARIABLES
            if name in self._base_environ
        }
        environment = self._environment.environment(
            self._descriptors[request.engine_id],
            overlay={
                **routing,
                **SessionWebOverlay.session_web_overlay().environment(None),
                **env_overlay,
            },
            python_env=self._python_env,
            source=self._base_environ,
        ).build()
        cwd = Path(request.cwd)
        run_dir = None if request.run_dir is None else cwd / request.run_dir
        stdout: int | TextIO = asyncio.subprocess.PIPE
        stderr: int | TextIO = asyncio.subprocess.PIPE
        files: tuple[TextIO, TextIO] | None = None
        if request.purpose is RunPurpose.RUN and not request.capture_output:
            diagnostics = cwd / ".vibey" / "diagnostics"
            files = (
                self._worktree_files.open_write(diagnostics / f"{request.run_id}.stdout"),
                self._worktree_files.open_write(diagnostics / f"{request.run_id}.stderr"),
            )
            stdout, stderr = files
        try:
            process = await self._spawner.spawn(
                argv,
                env=environment,
                stdout=stdout,
                stderr=stderr,
                cwd=cwd,
                start_new_session=True,
            )
        except BaseException:
            for handle in files or ():
                handle.close()
            raise
        return LocalRun(
            process=process,
            engine_id=EngineId(request.engine_id),
            run_dir=run_dir,
            reaper=self._reaper,
            worktree_files=self._worktree_files,
            output_files=files,
        )
