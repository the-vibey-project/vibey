# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `ConfiguredMediaCatalog` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.services.interfaces.media_provider_interface import (
        MediaProviderInterface,
    )
    from vibey.domain.engine.services.interfaces.media_config_interface import MediaConfigInterface


@runtime_checkable
class ConfiguredMediaCatalogInterface(Protocol):
    def providers_for(self, config: MediaConfigInterface) -> tuple[MediaProviderInterface, ...]: ...
