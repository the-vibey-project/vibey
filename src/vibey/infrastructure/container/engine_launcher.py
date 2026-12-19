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

from collections.abc import Mapping, Sequence
from pathlib import Path

from vibey.infrastructure.container.config import ContainerConfig
from vibey.infrastructure.container.egress_gate_lifecycle import DockerRunner
from vibey.infrastructure.container.interfaces.container_interfaces import (
    EgressGateLifecycleInterface,
)
from vibey.infrastructure.container.runtime import OciContainerExecutor


class EngineContainerLauncher:
    """Declared by `interfaces/container_interfaces.py::EngineLauncherInterface`."""

    def __init__(
        self,
        gate: EgressGateLifecycleInterface,
        *,
        image: str,
        runner: DockerRunner,
        executor: OciContainerExecutor | None = None,
    ) -> None:
        self._gate = gate
        self._image = image
        self._run = runner
        self._executor = executor or OciContainerExecutor(runtime_binary="docker")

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
        built[index:index] = ["-i", "--init", "--name", self.name(run_id)]
        return built

    async def kill(self, run_id: str) -> None:
        await self._run(["docker", "rm", "-f", self.name(run_id)])
