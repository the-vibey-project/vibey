# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.provision_spec import ProvisionSpec


@runtime_checkable
class BuildProvisionerInterface(Protocol):
    async def provision(self, worktree_path: Path, spec: ProvisionSpec) -> tuple[Path, ...]: ...
