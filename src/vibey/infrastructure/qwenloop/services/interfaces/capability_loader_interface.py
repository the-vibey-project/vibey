# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.qwenloop.services.interfaces.loaded_capabilities_interface import (
        LoadedCapabilitiesInterface,
    )


@runtime_checkable
class CapabilityLoaderInterface(Protocol):
    def load(self, path: Path, *, cwd: Path) -> LoadedCapabilitiesInterface:
        """The run's snapshot from the document at `path`, for a run in `cwd`. Raises
        `CapabilityRefused`, naming only `path`, when the document is refused or cannot be read;
        the run then does not start."""
        ...
