# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.engine.services.interfaces.remote_workflows_settings_interface import (
        RemoteWorkflowsSettingsInterface,
    )


@runtime_checkable
class RemoteWorkflowsSettingsLoaderInterface(Protocol):
    """Reads the settings from the environment, each with its declared default."""

    def load(self, environ: Mapping[str, str]) -> RemoteWorkflowsSettingsInterface:
        """The settings; raises `ValueError` for a value that is not one."""
        ...
