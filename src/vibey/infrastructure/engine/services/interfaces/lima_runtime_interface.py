# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `LimaRuntime` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.engine.models.vm_spec import VmSpec


@runtime_checkable
class LimaRuntimeInterface(Protocol):
    def is_installed(self) -> bool: ...

    async def diagnose(self) -> str | None: ...

    def create_argv(self, spec: VmSpec) -> list[str]: ...

    async def create(self, spec: VmSpec) -> None: ...

    async def start(self, name: str) -> None: ...

    async def probe(self, name: str, script: str) -> int: ...

    def shell_argv(
        self,
        name: str,
        argv: Sequence[str],
        *,
        worktree: Path,
        forward: Sequence[str],
        fixed_env: Mapping[str, str],
    ) -> list[str]:
        """`env LIMA_SHELLENV_ALLOW=NAMES limactl shell ... -- env K=V ... argv`."""
        ...

    async def destroy(self, name: str) -> bool:
        """Stop and delete the instance, and say whether it is **confirmed gone**: the listing answered and no longer names it. A delete that reported success but whose listing cannot be read is not confirmed, because what follows (putting the worktree's `.git` back) is only safe once nothing in the guest can write to it."""
        ...

    async def owned(self) -> list[str]: ...
