# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from collections.abc import Awaitable, Callable, Mapping
from typing import Any


class PeerInterface:
    """The contract for a bidirectional line-delimited JSON-RPC 2.0 peer."""

    RequestHandler = Callable[[str, Mapping[str, Any]], Awaitable[Mapping[str, Any]]]

    NotificationHandler = Callable[[str, Mapping[str, Any]], Awaitable[None]]
