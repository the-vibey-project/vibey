# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.engine.models.state_sync_settings import StateSyncSettings


@runtime_checkable
class StateSyncSettingsLoaderInterface(Protocol):
    """Reads the settings from an environment."""

    def load(self, environ: Mapping[str, str]) -> StateSyncSettings: ...
