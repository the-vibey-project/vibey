# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""ADR-0046 §3's run executor.

It runs only the binaries of its own loop's adapters, only under the loop's root, with an
environment built from the loop's configuration -- never from a message (*Security impact*).
A request may name a profile this service declares (ADR-0139); the profile's environment policy
and isolation are then what the run gets.

A session never gets the service's own environment. It gets what a session a worker spawns
gets (`EngineEnvironmentPolicy`: the system basics and its adapter's declared names), the test
harness route, and its web access (`LoopRunWeb`).
"""

from __future__ import annotations

import asyncio
import functools
from collections.abc import Mapping
from contextlib import suppress
from pathlib import Path
from typing import TextIO

from vibey.domain.engine.contracts.run_request import RunRequest
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.isolation_level import IsolationLevel
from vibey.domain.engine.models.run_purpose import RunPurpose
from vibey.domain.engine.services.interfaces.run_args_policy_interface import (
    RunArgsPolicyInterface,
)
from vibey.infrastructure.engine.services.child_environment import ChildEnvironment
from vibey.infrastructure.engine.services.claudeloop_local_descriptors import (
    ClaudeloopLocalDescriptors,
)
from vibey.infrastructure.engine.services.contained_files import ContainedFiles
from vibey.infrastructure.engine.services.interfaces.asyncio_process_spawner_interface import (
    AsyncioProcessSpawnerInterface,
)
from vibey.infrastructure.engine.services.interfaces.engine_launcher_interface import (
    EngineLauncherInterface,
)
from vibey.infrastructure.engine.services.interfaces.executable_locator_interface import (
    ExecutableLocatorInterface,
)
from vibey.infrastructure.engine.services.interfaces.local_run_executor_interface import (
    LocalRunExecutorInterface,
)
from vibey.infrastructure.engine.services.interfaces.loop_run_profiles_interface import (
    LoopRunProfilesInterface,
)
from vibey.infrastructure.engine.services.interfaces.loop_run_web_interface import (
    LoopRunWebInterface,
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
from vibey.infrastructure.engine.services.loop_run_profiles import LoopRunProfiles
from vibey.infrastructure.engine.services.loop_run_web import LoopRunWeb
from vibey.infrastructure.engine.services.orchestrator_python_env import OrchestratorPythonEnv
from vibey.infrastructure.engine.services.plain_files import PlainFiles
from vibey.infrastructure.engine.services.refusing_reads import RefusingReads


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
        profiles: LoopRunProfilesInterface | None = None,
        web: LoopRunWebInterface | None = None,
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
        self._profiles = profiles or LoopRunProfiles({})
        self._web = web or LoopRunWeb(hub=None, snapshots=None)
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
        # The lock, the result and the captured output are written there by this process; a
        # session that replaced the folder with a link must not choose where (ADR-0139).
        if not (cwd / ".vibey" / "diagnostics").resolve().is_relative_to(cwd):
            return f"{request.cwd}/.vibey leaves the worktree through a link"
        return self._profiles.reason_to_reject(request) or self._web.reason_to_reject(request)

    async def start(self, request: RunRequest, *, env_overlay: Mapping[str, str]) -> LocalRun:
        binary = self._binaries[request.engine_id]
        argv = (self._locator.which(binary) or binary, *request.args)
        # The harness route is vibey's own, so no allow-list admits it: it is laid over.
        routing = {
            name: self._base_environ[name]
            for name in ChildEnvironment.HARNESS_ROUTING_VARIABLES
            if name in self._base_environ
        }
        environment = (
            self._profiles.environment_for(request)
            .environment(
                self._descriptors[request.engine_id],
                overlay={**routing, **self._web.environment(request), **env_overlay},
                python_env=self._python_env,
                source=self._base_environ,
            )
            .build()
        )
        cwd = Path(request.cwd)
        launcher = self._launcher(request, cwd)
        worktree_files = (
            self._worktree_files if launcher is None else RefusingReads(ContainedFiles(cwd))
        )
        run_dir = None if request.run_dir is None else cwd / request.run_dir
        stdout: int | TextIO = asyncio.subprocess.PIPE
        stderr: int | TextIO = asyncio.subprocess.PIPE
        files: tuple[TextIO, TextIO] | None = None
        if request.purpose is RunPurpose.RUN and not request.capture_output:
            diagnostics = cwd / ".vibey" / "diagnostics"
            files = (
                worktree_files.open_write(diagnostics / f"{request.run_id}.stdout"),
                worktree_files.open_write(diagnostics / f"{request.run_id}.stderr"),
            )
            stdout, stderr = files
        try:
            if launcher is not None:
                # The engine's binary is resolved inside the image, never on this host.
                wrapped = await launcher.wrap(
                    (binary, *request.args),
                    run_id=str(request.run_id),
                    worktree=cwd,
                    env=environment,
                )
                argv = (self._locator.which(wrapped[0]) or wrapped[0], *wrapped[1:])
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
            if launcher is not None:
                # `wrap` may have started the container; nothing else would remove it.
                with suppress(Exception):
                    await launcher.kill(str(request.run_id))
            raise
        return LocalRun(
            process=process,
            engine_id=EngineId(request.engine_id),
            run_dir=run_dir,
            reaper=self._reaper,
            worktree_files=worktree_files,
            output_files=files,
            on_release=(
                None if launcher is None else functools.partial(launcher.kill, str(request.run_id))
            ),
        )

    def _launcher(self, request: RunRequest, cwd: Path) -> EngineLauncherInterface | None:
        """What runs this request isolated, mirroring what a worker does itself: a `vm`
        launcher needs a run directory in a linked worktree, so DESIGN's and DECOMPOSE's
        command sessions and every probe stay on the host at `vm`."""
        launcher = self._profiles.launcher_for(request)
        if launcher is None or launcher.level is IsolationLevel.CONTAINER:
            return launcher
        return launcher if request.run_dir is not None else None
