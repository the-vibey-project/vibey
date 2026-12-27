# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `UvicornServer` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

import socket
from collections.abc import Sequence
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.engine.models.hub_tls import HubTls


@runtime_checkable
class UvicornServerInterface(Protocol):
    def bind(self, host: str, port: int) -> list[socket.socket]: ...

    async def serve(
        self, app: Any, *, sockets: Sequence[socket.socket], tls: HubTls | None = ...
    ) -> None: ...
