# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.gh.services.interfaces.channel_registry_interface import (
        ChannelRegistryInterface,
    )


@runtime_checkable
class ChannelRegistryLoaderInterface(Protocol):
    def load(self, path: Path) -> ChannelRegistryInterface: ...
