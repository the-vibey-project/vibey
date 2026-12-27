# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Hardened OCI container runtime wrapper for Docker / Podman execution (Milestone 9 task 9.1)."""

import asyncio
from collections.abc import Awaitable, Callable, Sequence
from contextlib import suppress

from vibey.infrastructure.engine.models.container_config import ContainerConfig
from vibey.infrastructure.engine.models.container_network_error import ContainerNetworkError
from vibey.infrastructure.engine.models.container_result import ContainerResult
from vibey.infrastructure.engine.services.executable_locator import (
    ExecutableLocator,
)
from vibey.infrastructure.engine.services.interfaces.executable_locator_interface import (
    ExecutableLocatorInterface,
)
from vibey.infrastructure.engine.services.interfaces.oci_container_executor_interface import (
    OciContainerExecutorInterface,
)


class OciContainerExecutor(OciContainerExecutorInterface):
    def __init__(
        self,
        *,
        runtime_binary: str | None = None,
        runner: Callable[[list[str]], Awaitable[tuple[int, str, str]]] | None = None,
        locator: ExecutableLocatorInterface | None = None,
    ) -> None:
        self._locator = locator or ExecutableLocator()
        self._runtime_binary = runtime_binary or self.detect_runtime(self._locator)
        self._runner = runner

    @staticmethod
    def detect_runtime(locator: ExecutableLocatorInterface | None = None) -> str:
        """`docker` if it is on PATH, else `podman`, else `docker` (so the error names it)."""
        which = (locator or ExecutableLocator()).which
        for candidate in ("docker", "podman"):
            if which(candidate) is not None:
                return candidate
        return "docker"

    def is_available(self) -> bool:
        return self._locator.which(self._runtime_binary) is not None

    def build_argv(self, config: ContainerConfig, inner_command: Sequence[str]) -> list[str]:
        argv: list[str] = [self._runtime_binary, "run", "--rm"]

        if config.read_only_root:
            argv.append("--read-only")

        argv.append(f"--network={self._network(config)}")

        if config.memory_limit:
            argv.append(f"--memory={config.memory_limit}")

        if config.cpu_limit:
            argv.append(f"--cpus={config.cpu_limit}")

        for cap in config.drop_capabilities:
            argv.append(f"--cap-drop={cap}")

        for sec_opt in config.security_options:
            argv.append(f"--security-opt={sec_opt}")

        for tmpfs in config.tmpfs_mounts:
            argv.extend(["--tmpfs", tmpfs])

        resolved_worktree = config.worktree_path.resolve()
        argv.extend(["-v", f"{resolved_worktree}:{config.container_worktree_path}:rw"])
        for relative in config.read_only_paths:
            if (resolved_worktree / relative).exists():
                target = f"{config.container_worktree_path}/{relative}"
                argv.extend(["-v", f"{resolved_worktree / relative}:{target}:ro"])
        argv.extend(["-w", config.container_worktree_path])

        for k, v in self._environment(config).items():
            argv.extend(["-e", f"{k}={v}"])

        for name in config.secret_env:
            argv.extend(["-e", name])

        argv.append(config.image)
        argv.extend(inner_command)
        return argv

    @staticmethod
    def _network(config: ContainerConfig) -> str:
        """Fail closed: the network is `none`, or it is a named network whose only route out
        is the egress proxy. Anything else -- no setting, the runtime's default bridge, `host`
        -- is egress no allow-list governs, and is refused rather than passed on."""
        if config.egress_proxy is None:
            if config.network_mode != "none":
                raise ContainerNetworkError(
                    f"network {config.network_mode!r} has no egress allow-list: "
                    "use 'none', or give an egress_proxy and a network that only reaches it"
                )
            return "none"
        if config.network_mode in ("", "none", "host", "bridge", "default"):
            raise ContainerNetworkError(
                f"network {config.network_mode!r} cannot be the allow-listed network: "
                "name an internal network whose only route out is the egress proxy"
            )
        return config.network_mode

    @staticmethod
    def _environment(config: ContainerConfig) -> dict[str, str]:
        """The caller's variables, plus the proxy for every client that honours one. The
        proxy's variables win, so a job cannot be told to skip it by its own environment."""
        env = dict(config.env_vars)
        if config.egress_proxy is not None:
            url = f"http://{config.egress_proxy}"
            for name in ("HTTPS_PROXY", "https_proxy", "HTTP_PROXY", "http_proxy"):
                env[name] = url
            for name in ("NO_PROXY", "no_proxy"):
                env[name] = ""
        return env

    async def run(
        self,
        config: ContainerConfig,
        inner_command: Sequence[str],
        timeout_seconds: float = 300.0,
    ) -> ContainerResult:
        cmd = self.build_argv(config, inner_command)

        if self._runner is not None:
            code, out, err = await self._runner(cmd)
            return ContainerResult(exit_code=code, stdout=out, stderr=err)

        with suppress(Exception):
            proc = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            out_bytes, err_bytes = await asyncio.wait_for(
                proc.communicate(), timeout=timeout_seconds
            )
            return ContainerResult(
                exit_code=proc.returncode or 0,
                stdout=out_bytes.decode("utf-8", errors="replace"),
                stderr=err_bytes.decode("utf-8", errors="replace"),
            )

        return ContainerResult(exit_code=1, stdout="", stderr="Container execution failed")
