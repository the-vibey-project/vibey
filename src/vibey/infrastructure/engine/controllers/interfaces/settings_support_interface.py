# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `SettingsSupport` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.engine.controllers.interfaces.hub_settings_loader_interface import (
        HubSettingsLoaderInterface,
    )


@runtime_checkable
class SettingsSupportInterface(Protocol):
    @classmethod
    def hub_settings(cls) -> HubSettingsLoaderInterface: ...
