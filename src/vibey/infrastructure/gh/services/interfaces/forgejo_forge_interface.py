# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import Protocol, runtime_checkable

from vibey.infrastructure.gh.services.interfaces.forge_adapter_interface import (
    ForgeAdapterInterface,
)
from vibey.infrastructure.gh.services.interfaces.forgejo_restore_interface import (
    ForgejoRestoreInterface,
)


@runtime_checkable
class ForgejoForgeInterface(ForgeAdapterInterface, Protocol):
    """The Forgejo implementation of the forge-neutral adapter."""

    def restore_target(self, *, per_page: int) -> ForgejoRestoreInterface:
        """The same repository, as the target of a restore."""
        ...
