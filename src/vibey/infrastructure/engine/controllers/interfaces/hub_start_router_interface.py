# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `HubStartRouter` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.services.interfaces.acp_keep_alive_interface import (
        AcpKeepAliveInterface,
    )


@runtime_checkable
class HubStartRouterInterface(Protocol):
    def attach(self, keep_alive: AcpKeepAliveInterface) -> None: ...
