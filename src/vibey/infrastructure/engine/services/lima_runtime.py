# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Lima (`limactl`) as the VM runtime: QEMU or Apple's Virtualization framework underneath, the
same commands on macOS and Linux, declared by `[isolation] vm_template`, never installed or
downloaded by vibey.

Lima is the choice because it is the one hypervisor front end that exists on both of the
platforms the family runs on, is open source, takes a declarative instance definition, and gives
a command (`limactl shell`) whose stdin and stdout are the engine's. Every limactl call here is
an argument vector through the injected runner; nothing goes through a shell on the host.

What the instance is allowed, set on the command line so the template cannot widen it:

- the mounts are exactly the one worktree, read-write (`.mounts` is replaced, which drops the
  default template's read-only $HOME mount: the guest sees no other file of the host);
- no `containerd`, no port forwards from the guest, no SSH agent forwarding;
- the provision script (`GuestScripts.provision`) closes the network to the egress gate.
"""

from __future__ import annotations

import asyncio
import json
import shutil
from collections.abc import Callable, Mapping, Sequence
from contextlib import suppress
from pathlib import Path

from vibey.infrastructure.engine.models.engine_config import EngineConfig
from vibey.infrastructure.engine.models.vm_config import VmConfig
from vibey.infrastructure.engine.models.vm_runtime_error import VmRuntimeError
from vibey.infrastructure.engine.models.vm_spec import VmSpec
from vibey.infrastructure.engine.services.egress_gate_lifecycle import EgressGateLifecycle
from vibey.infrastructure.engine.services.guest_scripts import GuestScripts
from vibey.infrastructure.engine.services.interfaces.lima_runtime_interface import (
    LimaRuntimeInterface,
)


class LimaRuntime(LimaRuntimeInterface):
    """Declared by `interfaces/vm_interfaces.py::VmRuntimeInterface`."""

    UNAVAILABLE = (
        "vibey doctor: isolation.level is 'vm' but the Lima command {binary!r} was not found. "
        "vibey never installs a hypervisor. Install Lima (https://lima-vm.io: 'brew install lima' on "
        "macOS, your distribution's package or the release archive on Linux), or declare its path "
        "with [isolation] vm_limactl, or set isolation.level to 'worktree' or 'container'."
    )

    def __init__(
        self,
        config: VmConfig,
        runner: EgressGateLifecycle.DockerRunner,
        *,
        which: Callable[[str], str | None] = shutil.which,
        start_timeout_seconds: float = 900.0,
    ) -> None:
        self._config = config
        self._run = runner
        self._which = which
        self._timeout = start_timeout_seconds

    def is_installed(self) -> bool:
        return self._which(self._config.limactl) is not None

    async def diagnose(self) -> str | None:
        if not self.is_installed():
            return LimaRuntime.UNAVAILABLE.format(binary=self._config.limactl)
        code, _, err = await self._run([self._config.limactl, "--version"])
        if code != 0:
            return (
                f"vibey doctor: '{self._config.limactl} --version' failed ({err.strip()[:200]}); "
                "reinstall Lima or point [isolation] vm_limactl at a working one"
            )
        return None

    @staticmethod
    def _set(expression: str) -> list[str]:
        return ["--set", expression]

    def create_argv(self, spec: VmSpec) -> list[str]:
        c = self._config
        mounts = [{"location": str(spec.worktree.resolve()), "writable": True}]
        provision = [
            {"mode": "system", "script": GuestScripts.provision(spec.proxy_host, spec.proxy_port)}
        ]
        ignore_all = [{"guestPortRange": [1, 65535], "ignore": True}]
        return [
            c.limactl, "create", "--tty=false", "--name", spec.name,
            "--cpus", str(c.cpus), "--memory", str(c.memory_gib), "--disk", str(c.disk_gib),
            *self._set(f".mounts = {json.dumps(mounts)}"),
            *self._set(f".provision = {json.dumps(provision)}"),
            *self._set(".containerd = {\"system\": false, \"user\": false}"),
            *self._set(f".portForwards = {json.dumps(ignore_all)}"),
            *self._set(".ssh.forwardAgent = false"),
            *self._set(f".param = {json.dumps({'vibey_run': spec.run_id})}"),
            c.template,
        ]  # fmt: skip

    async def create(self, spec: VmSpec) -> None:
        await self._checked(self.create_argv(spec), "create")

    async def start(self, name: str) -> None:
        await self._checked([self._config.limactl, "start", "--tty=false", name], "start")

    async def _checked(self, argv: list[str], verb: str) -> None:
        try:
            code, _, err = await asyncio.wait_for(self._run(argv), timeout=self._timeout)
        except TimeoutError as error:
            raise VmRuntimeError(
                f"limactl {verb} did not finish in {self._timeout:.0f}s"
            ) from error
        if code != 0:
            raise VmRuntimeError(f"limactl {verb} failed: {err.strip()[:300]}")

    async def probe(self, name: str, script: str) -> int:
        code, _, _ = await self._run(
            [self._config.limactl, "shell", "--tty=false", name, "--", "bash", "-c", script]
        )
        return code

    def shell_argv(
        self, name: str, argv: Sequence[str], *, worktree: Path, forward: Sequence[str],
        fixed_env: Mapping[str, str],
    ) -> list[str]:  # fmt: skip
        """`env LIMA_SHELLENV_ALLOW=NAMES limactl shell ... -- env K=V ... argv`.

        The names in `forward` are the engine's allow-listed variables; Lima copies each from the
        client's own environment into the guest, so a credential's value is never in this argument
        list (`ps` on the host). `fixed_env` is for values that are not secret (the proxy) and is
        applied last in the guest, so the job's own environment cannot undo it.
        """
        return [
            "env", f"LIMA_SHELLENV_ALLOW={','.join(forward)}",
            self._config.limactl, "shell", "--tty=false", "--workdir", str(worktree.resolve()),
            name, "--", "env", *(f"{key}={value}" for key, value in fixed_env.items()), *argv,
        ]  # fmt: skip

    async def destroy(self, name: str) -> bool:
        """Stop and delete the instance, and say whether it is **confirmed gone**: the listing
        answered and no longer names it. A delete that reported success but whose listing cannot
        be read is not confirmed, because what follows (putting the worktree's `.git` back) is
        only safe once nothing in the guest can write to it."""
        for verb in (["stop", "--force"], ["delete", "--force"]):
            with suppress(Exception):
                await self._run([self._config.limactl, *verb, name])
        with suppress(Exception):
            listed = await self._listed()
            return listed is not None and name not in listed
        return False

    async def owned(self) -> list[str]:
        return await self._listed() or []

    async def _listed(self) -> list[str] | None:
        """The prefixed instances, or None when `limactl list` did not answer."""
        code, out, _ = await self._run([self._config.limactl, "list", "--format", "json"])
        if code != 0:
            return None
        names: list[str] = []
        for line in out.splitlines():
            try:
                record = json.loads(line)
            except ValueError:
                continue
            name = record.get("name") if isinstance(record, dict) else None
            if isinstance(name, str) and name.startswith(EngineConfig.INSTANCE_PREFIX):
                names.append(name)
        return names
