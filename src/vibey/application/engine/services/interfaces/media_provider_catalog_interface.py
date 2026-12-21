# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.services.interfaces.media_provider_interface import (
        MediaProviderInterface,
    )


@runtime_checkable
class MediaProviderCatalogInterface(Protocol):
    def providers_for(self, config: Any) -> tuple[MediaProviderInterface, ...]:
        """Every provider a project may use: the sovereign default, then each one its
        `[media.providers]` declares. Pure construction; nothing is contacted."""
        ...
