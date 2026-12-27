# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Starts the runner's egress gate for container jobs and proves the network is closed.

The gate itself is not new: it is `vibey/infrastructure/gh/templates/runner/egress/egress_gate.py` (ADR-0083),
the `CONNECT`-only HTTPS proxy that resolves each name itself and refuses a non-public address.
This class only runs it for a worker: an `--internal` Docker network, the gate container on that
network and on the default one, started with `EGRESS_ALLOW` from `[isolation] egress` and
`EGRESS_MODEL_GATE=off` (a job is not handed the host's model server).

`--internal` is the whole isolation, so it is verified and never assumed: a network of that
name that exists and is not internal is refused, as the runner's supervisor refuses it.
"""

from __future__ import annotations

import asyncio
import hashlib
import importlib.resources
import os
import uuid
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Final

from vibey.domain.engine.services.interfaces.egress_policy_interface import EgressPolicyInterface
from vibey.infrastructure.engine.models.container_network_error import ContainerNetworkError
from vibey.infrastructure.engine.models.egress_gate_error import EgressGateError
from vibey.infrastructure.engine.models.gate_endpoint import GateEndpoint
from vibey.infrastructure.engine.services.interfaces.egress_gate_lifecycle_interface import (
    EgressGateLifecycleInterface,
)


class EgressGateLifecycle(EgressGateLifecycleInterface):
    """Declared by `interfaces/container_interfaces.py::EgressGateLifecycleInterface`."""

    DockerRunner = Callable[[list[str]], Awaitable[tuple[int, str, str]]]

    GATE_PORT: Final = 3128

    _UP: Final = "egress gate up"

    def __init__(
        self,
        policy: EgressPolicyInterface,
        *,
        image: str,
        runner: EgressGateLifecycle.DockerRunner,
        runtime: str = "docker",
        network: str | None = None,
        name: str | None = None,
        gate_dir: Path | None = None,
        wait_seconds: int = 30,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ) -> None:
        self._policy = policy
        self._image = image
        self._run = runner
        # Named from the policy and the image (to read in `docker ps`) and from a token unique to
        # this lifecycle. The network is the isolation boundary between projects: every run
        # container on it can reach every other and the gate, so two projects (or two workers)
        # that happened to declare the same policy must never share one. `--internal` blocks the
        # way out, not the way across. One lifecycle is one project's worker, so its jobs share
        # a segment and nothing else's do; `stop` removes the gate and then the network.
        digest = hashlib.sha256(f"{policy.allow_list}\n{image}".encode()).hexdigest()[:10]
        token = uuid.uuid4().hex[:8]
        self._runtime = runtime
        self._network = network or f"vibey-job-egress-{digest}-{token}"
        self._name = name or f"vibey-job-egress-gate-{digest}-{token}"
        self._gate_dir = gate_dir or self._shipped_gate_dir()
        self._wait = wait_seconds
        self._sleep = sleep
        self._endpoint: GateEndpoint | None = None

    @staticmethod
    def _shipped_gate_dir() -> Path:
        # The gate ships inside vibey-gh's templates; reading it from there keeps one copy.
        return Path(
            str(
                importlib.resources.files("vibey.infrastructure.gh")
                / "templates"
                / "runner"
                / "egress"
            )
        )

    async def ensure(self) -> GateEndpoint:
        if self._endpoint is not None:
            return self._endpoint
        await self._network_ready()
        await self._docker("rm", "-f", self._name, check=False)
        await self._docker(
            "run", "-d", "--name", self._name, "--label", "vibey-egress-gate=1",
            "--label", f"vibey-owner={os.getpid()}", "--read-only", "--cap-drop", "ALL",
            "--security-opt", "no-new-privileges", "--pids-limit", "256", "--memory", "256m",
            "-v", f"{self._gate_dir}:/egress:ro",
            "-e", "PYTHONDONTWRITEBYTECODE=1",
            "-e", f"EGRESS_ALLOW={self._policy.allow_list}",
            "-e", "EGRESS_MODEL_GATE=off",
            "--entrypoint", "python3", self._image, "/egress/egress_gate.py",
        )  # fmt: skip
        await self._docker("network", "connect", self._network, self._name)
        await self._until_up()
        self._endpoint = GateEndpoint(
            self._network, f"{self._name}:{EgressGateLifecycle.GATE_PORT}"
        )
        return self._endpoint

    async def stop(self) -> None:
        self._endpoint = None
        await self._docker("rm", "-f", self._name, check=False)
        # Fails while a run container is still on it: `EngineContainerLauncher.close` removes
        # those first, and a network that outlives a crash is found by its name and removed.
        await self._docker("network", "rm", self._network, check=False)

    async def _network_ready(self) -> None:
        code, _, _ = await self._run([self._runtime, "network", "inspect", self._network])
        if code != 0:
            await self._docker(
                "network",
                "create",
                "--internal",
                "--label",
                f"vibey-owner={os.getpid()}",
                self._network,
            )
        _, internal, _ = await self._run(
            [self._runtime, "network", "inspect", "-f", "{{.Internal}}", self._network]
        )
        if internal.strip() != "true":
            raise ContainerNetworkError(
                f"docker network {self._network!r} is not --internal, so a job on it would "
                "have a route out: remove it (with nothing attached) and it is made correctly"
            )

    async def _until_up(self) -> None:
        for _ in range(self._wait):
            _, out, err = await self._run([self._runtime, "logs", self._name])
            if EgressGateLifecycle._UP in out + err:
                return
            await self._sleep(1)
        raise EgressGateError(f"the egress gate {self._name} did not come up")

    async def _docker(self, *args: str, check: bool = True) -> None:
        code, _, err = await self._run([self._runtime, *args])
        if check and code != 0:
            raise EgressGateError(f"docker {args[0]} failed: {err.strip()[:200]}")
