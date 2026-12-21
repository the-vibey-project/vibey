# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Runs an engine session in a hardened container instead of directly on the host.

`LoopProcessAdapter` builds the engine's argv and environment as it always has; at `container`
isolation this class turns them into one `docker run -i` command. What the container gets:

- the worktree, mounted at the same path, so every path the engine writes and the adapter reads
  (`.vibey/`, the run directory, the stop file) is the same on both sides;
- no network but the egress gate's (`EgressGateLifecycle`), with the gate as `HTTPS_PROXY`;
- the engine's allow-listed environment and nothing else, every variable passed by name
  (`-e NAME`), so a value is read from the docker client's environment and a credential is never
  printed in `ps`.

The container is named per run so `kill` can remove it: signalling the `docker run` client does
not stop the container once the client is killed outright.
"""

from __future__ import annotations

import os
from collections.abc import Mapping, Sequence
from contextlib import suppress
from pathlib import Path

from vibey.domain.engine.models.isolation_level import IsolationLevel
from vibey.infrastructure.engine.models.container_config import ContainerConfig
from vibey.infrastructure.engine.services.egress_gate_lifecycle import EgressGateLifecycle
from vibey.infrastructure.engine.services.interfaces.egress_gate_lifecycle_interface import (
    EgressGateLifecycleInterface,
)
from vibey.infrastructure.engine.services.interfaces.engine_container_launcher_interface import (
    EngineContainerLauncherInterface,
)
from vibey.infrastructure.engine.services.oci_container_executor import OciContainerExecutor
from vibey.infrastructure.engine.services.orphan_reaper import OrphanReaper


class EngineContainerLauncher(EngineContainerLauncherInterface):
    """Declared by `interfaces/container_interfaces.py::EngineLauncherInterface`."""

    _launchers: list[EngineContainerLauncher] = []

    """Every launcher built in this process, for `close_all`. Module-level for the same reason as
the adapter's session registry: the worker's shutdown has no handle on them."""

    level = IsolationLevel.CONTAINER

    def __init__(
        self,
        gate: EgressGateLifecycleInterface,
        *,
        image: str,
        runner: EgressGateLifecycle.DockerRunner,
        runtime: str = "docker",
        executor: OciContainerExecutor | None = None,
    ) -> None:
        self._gate = gate
        self._image = image
        self._run = runner
        self._runtime = runtime
        self._executor = executor or OciContainerExecutor(runtime_binary=runtime)
        self._runs: set[str] = set()
        EngineContainerLauncher._launchers.append(self)

    @staticmethod
    def name(run_id: str) -> str:
        return f"vibey-run-{run_id}"

    async def wrap(
        self, argv: Sequence[str], *, run_id: str, worktree: Path, env: Mapping[str, str]
    ) -> list[str]:
        endpoint = await self._gate.ensure()
        config = ContainerConfig(
            image=self._image,
            worktree_path=worktree,
            container_worktree_path=str(worktree.resolve()),
            # `.git` is the one path host git trusts inside a worktree: a gitlink the session
            # could rewrite would send the next host `git` call (hooks included) to a directory
            # of its choosing. It is read-only in the container.
            read_only_paths=(".git",),
            network_mode=endpoint.network,
            egress_proxy=endpoint.proxy,
            secret_env=tuple(env),
        )
        built = self._executor.build_argv(config, list(argv))
        # `-i` keeps stdin open for `send_prompt`; `--init` reaps what the engine starts.
        index = built.index("--rm") + 1
        built[index:index] = [
            "-i", "--init", "--name", self.name(run_id), "--label", f"vibey-run={run_id}", "--label", f"vibey-owner={os.getpid()}",
        ]  # fmt: skip
        self._runs.add(run_id)
        return built

    async def kill(self, run_id: str) -> None:
        self._runs.discard(run_id)
        await self._run([self._runtime, "rm", "-f", self.name(run_id)])

    async def close(self) -> None:
        """Remove every run container this launcher started and its gate. Never raises: it
        runs in the worker's shutdown, where housekeeping that failed must not fail the exit."""
        for run_id in sorted(self._runs):
            with suppress(Exception):
                await self.kill(run_id)
        with suppress(Exception):
            await self._gate.stop()

    async def reap_orphans(self) -> int:
        """Remove what workers that were killed outright left on this daemon."""
        return await OrphanReaper(self._run, runtime=self._runtime).reap()

    @classmethod
    async def reap_all_orphans(cls) -> int:
        """`reap_orphans` once per runtime in use; the worker calls it as it starts."""
        seen: set[str] = set()
        removed = 0
        for launcher in list(EngineContainerLauncher._launchers):
            if launcher._runtime not in seen:
                seen.add(launcher._runtime)
                removed += await launcher.reap_orphans()
        return removed

    @classmethod
    async def close_all(cls) -> int:
        """Close every launcher in this process; return how many. The worker calls this on its
        way out, beside `LoopProcessAdapter.end_active_sessions`: signalling the `docker run`
        client does not stop a container once the client is killed outright."""
        closing = list(EngineContainerLauncher._launchers)
        EngineContainerLauncher._launchers.clear()
        for launcher in closing:
            await launcher.close()
        return len(closing)
