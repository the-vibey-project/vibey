# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `StdioTransport` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from typing import Protocol, runtime_checkable


@runtime_checkable
class StdioTransportInterface(Protocol):
    async def open(self) -> tuple[asyncio.StreamReader, Callable[[str], Awaitable[None]]]: ...

    async def close(self, grace_seconds: float) -> None: ...

    def describe(self) -> str: ...
