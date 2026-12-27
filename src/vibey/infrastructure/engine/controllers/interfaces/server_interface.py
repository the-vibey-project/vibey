# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Server` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.engine.controllers.interfaces.local_names_interface import (
        LocalNamesInterface,
    )
    from vibey.infrastructure.engine.controllers.interfaces.uvicorn_server_interface import (
        UvicornServerInterface,
    )


@runtime_checkable
class ServerInterface(Protocol):
    @classmethod
    def hub_server(cls) -> UvicornServerInterface: ...

    @classmethod
    def local_names(cls) -> LocalNamesInterface: ...
