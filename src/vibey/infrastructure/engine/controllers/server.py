# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import functools
from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    pass
    from vibey.infrastructure.engine.controllers.uvicorn_server import UvicornServer
from vibey.infrastructure.engine.controllers.interfaces.server_interface import ServerInterface
from vibey.infrastructure.engine.controllers.local_names import LocalNames


class Server(ServerInterface):
    """Running the hub's app, and the names this computer answers to on the LAN.

    `UvicornServer` serves an ASGI app until it is told to stop; `vibey serve` awaits it
    inside the resources it opened, so the database pool lives exactly as long as the hub.

    `LocalNames` lists the names a device on the LAN may put in `Host` to reach this
    computer: its host name, that name under `.local` (mDNS), and the addresses the name
    resolves to. With the LAN declared these join the loopback names on the allowlist; with
    it undeclared they are never consulted, and only loopback names are answered.
    """

    BACKLOG: Final = 2048

    """Connections the kernel queues before the hub accepts them: uvicorn's own default."""

    @classmethod
    @functools.cache
    def hub_server(cls) -> UvicornServer:
        from vibey.infrastructure.engine.controllers.uvicorn_server import UvicornServer

        return UvicornServer()

    @classmethod
    @functools.cache
    def local_names(cls) -> LocalNames:
        return LocalNames()
