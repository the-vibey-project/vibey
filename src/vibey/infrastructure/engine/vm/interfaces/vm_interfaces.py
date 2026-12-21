# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Contracts behind the VM launcher.

Mirror `vm/lima_runtime.py`, `vm/gitlink_seal.py` and `vm/host_egress_gate.py` (ADR-0016).
Interfaces declare; they never consume. The launcher itself is declared by the container
package's `EngineLauncherInterface`, and the gate by its `EgressGateLifecycleInterface`: the
same two ports, so `LoopProcessAdapter` cannot tell which isolation it runs under.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Protocol, runtime_checkable

from vibey.infrastructure.engine.vm.config import VmSpec


@runtime_checkable
class VmRuntimeInterface(Protocol):
    async def diagnose(self) -> str | None:
        """None when the hypervisor tooling answers, else the doctor-style reason it does not."""
        ...

    async def create(self, spec: VmSpec) -> None:
        """Define the instance. Raises `VmRuntimeError` when the tooling refuses."""
        ...

    async def start(self, name: str) -> None:
        """Boot it. Raises `VmRuntimeError` when it does not come up."""
        ...

    async def probe(self, name: str, script: str) -> int:
        """Run `script` in the guest and return its exit code."""
        ...

    def shell_argv(
        self, name: str, argv: Sequence[str], *, worktree: Path, forward: Sequence[str],
        fixed_env: Mapping[str, str],
    ) -> list[str]:  # fmt: skip
        """The host command that runs `argv` in the guest with stdin and stdout attached."""
        ...

    async def destroy(self, name: str) -> bool:
        """Stop and delete the instance, whatever state it is in. Never raises; True only when
        the instance is confirmed gone."""
        ...

    async def owned(self) -> list[str]:
        """The names of every instance carrying this package's prefix."""
        ...


@runtime_checkable
class GitlinkSealInterface(Protocol):
    @property
    def path(self) -> Path:
        """The `.git` file it keeps."""
        ...

    def quarantine(self) -> None:
        """Move the `.git` file aside so host `git` fails in this worktree until `restore`."""
        ...

    def restore(self) -> bool:
        """Put the worktree's `.git` file back as it was taken; True when it had been changed."""
        ...
