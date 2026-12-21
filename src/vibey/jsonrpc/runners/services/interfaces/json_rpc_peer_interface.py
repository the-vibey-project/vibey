# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class JsonRpcPeerInterface(Protocol):
    async def run(self) -> None:
        """Serve inbound messages until EOF, then fail pending requests and stop the handlers."""
        ...

    async def request(
        self, method: str, params: Mapping[str, Any], *, timeout: float | None = ...
    ) -> Mapping[str, Any]:
        """Send a request and await its result; raises RpcError, PeerClosed, PeerCancelled or TimeoutError."""
        ...

    async def notify(self, method: str, params: Mapping[str, Any]) -> None:
        """Send a notification, which never receives a reply."""
        ...

    def cancel_outbound(
        self, predicate: Callable[[str, Mapping[str, Any]], bool]
    ) -> tuple[str, ...]:
        """Resolve matching pending outbound requests with PeerCancelled; return their ids."""
        ...
