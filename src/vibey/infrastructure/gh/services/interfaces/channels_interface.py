# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Channels` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.gh.services.interfaces.channel_registry_loader_interface import (
        ChannelRegistryLoaderInterface,
    )
    from vibey.infrastructure.gh.services.interfaces.channel_renderer_interface import (
        ChannelRendererInterface,
    )


@runtime_checkable
class ChannelsInterface(Protocol):
    @classmethod
    def channel_registry_loader(cls) -> ChannelRegistryLoaderInterface: ...

    @classmethod
    def channel_renderer(cls) -> ChannelRendererInterface: ...
