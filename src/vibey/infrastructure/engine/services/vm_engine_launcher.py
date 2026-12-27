# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Runs an engine session in a Lima VM instead of directly on the host.

The same port the container launcher fills (`EngineLauncherInterface`), so `LoopProcessAdapter`
cannot tell the two apart and applies the same symlink-safe reads and writes to the worktree
(`ContainedFiles`) because it has a launcher. What the session gets:

- its own kernel: a VM of its own per run, named `vibey-vm-<worker>-<run id>` (the label);
- the worktree, mounted at the same path and nothing else of the host (`LimaRuntime`);
- no network but the egress gate, **proved before the engine starts** (the four probes in
  `_verify`): the gate answers, a direct connection to a public address is refused, and the
  session's user cannot `sudo`. A guest that fails any of them is destroyed and the run does not
  start;
- the engine's allow-listed environment, forwarded by name so no value is in a host argument list;
- a `.git` file that is put back if the session rewrote it (`GitlinkSeal`).

Nothing here has run against a real hypervisor: see `SECURITY.md` for what is and is not proved.
"""

from __future__ import annotations

import uuid
from collections.abc import Mapping, Sequence
from contextlib import suppress
from pathlib import Path

import structlog

from vibey.domain.engine.models.isolation_level import IsolationLevel
from vibey.infrastructure.engine.models.engine_config import EngineConfig
from vibey.infrastructure.engine.models.vm_runtime_error import VmRuntimeError
from vibey.infrastructure.engine.models.vm_runtime_unavailable import VmRuntimeUnavailable
from vibey.infrastructure.engine.models.vm_spec import VmSpec
from vibey.infrastructure.engine.services.gitlink_seal import GitlinkSeal
from vibey.infrastructure.engine.services.guest_scripts import GuestScripts
from vibey.infrastructure.engine.services.interfaces.egress_gate_lifecycle_interface import (
    EgressGateLifecycleInterface,
)
from vibey.infrastructure.engine.services.interfaces.gitlink_seal_interface import (
    GitlinkSealInterface,
)
from vibey.infrastructure.engine.services.interfaces.vm_engine_launcher_interface import (
    VmEngineLauncherInterface,
)
from vibey.infrastructure.engine.services.interfaces.vm_runtime_interface import VmRuntimeInterface


class VmEngineLauncher(VmEngineLauncherInterface):
    """Declared by the container package's `EngineLauncherInterface`."""

    logger = structlog.get_logger(__name__)

    _launchers: list[VmEngineLauncher] = []

    """Every launcher built in this process, for `close_all`; module-level for the same reason as the
container launcher's: the worker's shutdown has no handle on them."""

    level = IsolationLevel.VM

    def __init__(
        self,
        runtime: VmRuntimeInterface,
        gate: EgressGateLifecycleInterface,
        *,
        worker: str | None = None,
        seal: type[GitlinkSeal] | None = None,
    ) -> None:
        self._runtime = runtime
        self._gate = gate
        self._worker = worker or uuid.uuid4().hex[:6]
        self._seal = seal or GitlinkSeal
        self._runs: dict[str, tuple[str, GitlinkSealInterface]] = {}
        self._checked = False
        VmEngineLauncher._launchers.append(self)

    def name(self, run_id: str) -> str:
        return f"{EngineConfig.INSTANCE_PREFIX}{self._worker}-{run_id}"

    async def wrap(
        self, argv: Sequence[str], *, run_id: str, worktree: Path, env: Mapping[str, str]
    ) -> list[str]:
        await self._require_runtime()
        endpoint = await self._gate.ensure()
        host, _, port = endpoint.proxy.rpartition(":")
        seal = self._seal.take(worktree)
        name = self.name(run_id)
        spec = VmSpec(name, run_id, worktree, host, int(port))
        try:
            await self._runtime.create(spec)
            await self._runtime.start(name)
            await self._verify(name, host, int(port))
        except BaseException:
            if not await self._runtime.destroy(name):
                # Nothing was run, so the gitlink is untouched; the instance is what is left.
                VmEngineLauncher.logger.warning("vm_instance_not_confirmed_deleted", name=name)
            raise
        self._runs[run_id] = (name, seal)
        url = f"http://{endpoint.proxy}"
        proxy = {key: url for key in ("HTTPS_PROXY", "https_proxy", "HTTP_PROXY", "http_proxy")}
        proxy.update({"NO_PROXY": "", "no_proxy": ""})
        return self._runtime.shell_argv(
            name, argv, worktree=worktree, forward=tuple(env), fixed_env=proxy
        )

    async def _require_runtime(self) -> None:
        if self._checked:
            return
        problem = await self._runtime.diagnose()
        if problem is not None:
            raise VmRuntimeUnavailable(problem)
        self._checked = True

    async def _verify(self, name: str, host: str, port: int) -> None:
        proofs = (
            ("the egress gate is unreachable from the guest", GuestScripts.proxy_reachable(host, port)),
            ("the guest can reach a public address directly", GuestScripts.no_direct_egress()),
            ("the guest can resolve a public name on its own", GuestScripts.no_name_resolution()),
            ("the session's user can become root in the guest", GuestScripts.cannot_sudo()),
        )  # fmt: skip
        for failure, script in proofs:
            if await self._runtime.probe(name, script) != 0:
                raise VmRuntimeError(f"vm isolation not established: {failure}")

    async def kill(self, run_id: str) -> None:
        entry = self._runs.pop(run_id, None)
        if entry is None:
            return
        name, seal = entry
        # The guest is confirmed gone before the file is restored, so nothing can rewrite it
        # again. When it is not confirmed, the run stays recorded (`close` and a later `kill`
        # retry) and the worktree is left as the guest may have left it: raise, so the caller
        # does not go on to run host git or a gate command there.
        if not await self._runtime.destroy(name):
            self._runs[run_id] = entry
            # Host git then finds no repository here, whoever swallows the error below.
            seal.quarantine()
            raise VmRuntimeError(
                f"{name} is not confirmed deleted: {seal.path} was removed, so git fails in "
                f"that worktree until `limactl delete --force {name}` has succeeded and the run "
                "is stopped again"
            )
        seal.restore()

    async def orphans(self) -> list[str]:
        """Instances carrying the prefix that this launcher did not start: what a worker killed
        outright left behind. Another live worker's instances are in the list too."""
        mine = {name for name, _ in self._runs.values()}
        return [name for name in await self._runtime.owned() if name not in mine]

    async def reap_orphans(self) -> list[str]:
        """Destroy `orphans()`; the names confirmed gone. Never called by the worker itself: at its
        start it cannot tell a dead worker's instance from a live sibling's. Only when no other
        worker is running on this host."""
        found = await self.orphans()
        return [name for name in found if await self._runtime.destroy(name)]

    async def close(self) -> None:
        """Destroy every run's VM and stop the gate. Never raises: it runs in the worker's
        shutdown, where housekeeping that failed must not fail the exit."""
        for run_id in sorted(self._runs):
            with suppress(Exception):
                await self.kill(run_id)
        with suppress(Exception):
            await self._gate.stop()

    @classmethod
    async def close_all(cls) -> int:
        closing = list(VmEngineLauncher._launchers)
        VmEngineLauncher._launchers.clear()
        for launcher in closing:
            await launcher.close()
        return len(closing)
