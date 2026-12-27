# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.vibey_config import VibeyConfig


@runtime_checkable
class EnvironmentConfigLoaderInterface(Protocol):
    """What the environment alone declares, for a process with no vibey.toml."""

    def load(self, environ: Mapping[str, str] = ...) -> VibeyConfig:
        """The environment overlay parsed on its own; raises on a malformed value."""
        ...
