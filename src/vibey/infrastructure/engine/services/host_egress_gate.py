# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The runner's egress gate, run as a host process for a VM job.

The gate is the one the container launcher uses (`vibey_gh/templates/runner/egress/egress_gate.py`,
ADR-0083): a `CONNECT`-only HTTPS proxy over `[isolation] egress` that resolves each name itself
and refuses a non-public address. A container reaches it over an `--internal` Docker network; a
guest has no Docker network, so the gate runs on the host and the guest reaches it at Lima's
`host.lima.internal`, the only address the guest's firewall lets the session's user connect to
(`GuestScripts.provision`). The script binds all interfaces (its port is the only thing set
here), so the host's LAN can also reach the proxy; it is the allow-list that bounds what that
reaches, not the bind address.

One gate per worker, started on first use and stopped by `close`.
"""

from __future__ import annotations

import asyncio
import importlib.resources
import socket
import sys
from collections.abc import Callable
from contextlib import suppress
from pathlib import Path
from typing import Final

from vibey.domain.engine.services.interfaces.egress_policy_interface import EgressPolicyInterface
from vibey.infrastructure.engine.models.egress_gate_error import EgressGateError
from vibey.infrastructure.engine.models.gate_endpoint import GateEndpoint
from vibey.infrastructure.engine.services.interfaces.host_egress_gate_interface import (
    HostEgressGateInterface,
)


class HostEgressGate(HostEgressGateInterface):
    """Declared by the container package's `EgressGateLifecycleInterface`."""

    GUEST_HOST_NAME: Final = "host.lima.internal"

    _UP: Final = "egress gate up"

    def __init__(
        self,
        policy: EgressPolicyInterface,
        *,
        gate_script: Path | None = None,
        python: str = sys.executable,
        pick_port: Callable[[], int] | None = None,
        wait_seconds: float = 30.0,
        stop_grace_seconds: float = 5.0,
    ) -> None:
        self._policy = policy
        self._script = gate_script or Path(
            str(
                importlib.resources.files("vibey.infrastructure.gh")
                / "templates"
                / "runner"
                / "egress"
                / "egress_gate.py"
            )
        )
        self._python = python
        self._pick_port = pick_port or self.free_port
        self._wait = wait_seconds
        self._grace = stop_grace_seconds
        self._process: asyncio.subprocess.Process | None = None
        self._endpoint: GateEndpoint | None = None

    @staticmethod
    def free_port() -> int:
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            return int(probe.getsockname()[1])

    async def ensure(self) -> GateEndpoint:
        if self._endpoint is not None:
            return self._endpoint
        port = self._pick_port()
        # Only what the gate reads: nothing of the worker's environment (its DSN, its tokens).
        env = {
            "EGRESS_ALLOW": self._policy.allow_list,
            "EGRESS_MODEL_GATE": "off",
            "EGRESS_PROXY_PORT": str(port),
            "PYTHONDONTWRITEBYTECODE": "1",
        }
        process = await asyncio.create_subprocess_exec(
            self._python, str(self._script), env=env,
            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL,
        )  # fmt: skip
        self._process = process
        try:
            await asyncio.wait_for(self._until_up(process), timeout=self._wait)
        except (TimeoutError, EgressGateError) as error:
            await self.stop()
            raise EgressGateError(f"the host egress gate did not come up on port {port}") from error
        self._endpoint = GateEndpoint("host", f"{HostEgressGate.GUEST_HOST_NAME}:{port}")
        return self._endpoint

    @staticmethod
    async def _until_up(process: asyncio.subprocess.Process) -> None:
        assert process.stdout is not None  # nosec B101  # PIPE was asked for above
        while True:
            line = await process.stdout.readline()
            if not line:
                raise EgressGateError("the gate exited before it came up")
            if HostEgressGate._UP in line.decode(errors="replace"):
                return

    async def stop(self) -> None:
        self._endpoint = None
        process, self._process = self._process, None
        if process is None or process.returncode is not None:
            return
        with suppress(ProcessLookupError):
            process.terminate()
        try:
            await asyncio.wait_for(process.wait(), timeout=self._grace)
        except TimeoutError:
            with suppress(ProcessLookupError):
                process.kill()
            await process.wait()
