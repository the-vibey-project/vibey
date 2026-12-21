# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import Protocol, runtime_checkable

from vibey.infrastructure.gh.services.interfaces.forge_adapter_interface import (
    ForgeAdapterInterface,
)


@runtime_checkable
class ForgejoForgeInterface(ForgeAdapterInterface, Protocol):
    """The Forgejo implementation of the forge-neutral adapter."""
