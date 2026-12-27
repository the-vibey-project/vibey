# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `AsyncExt` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

import asyncio
from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class AsyncExtInterface(Protocol):
    @staticmethod
    def service_bus_transport_type() -> str:
        """Return ``amqp`` or ``websocket`` from ``SERVICE_BUS_TRANSPORT_TYPE``."""
        ...

    @staticmethod
    async def run_async_consumer(
        client: Any,
        queue_name: str,
        handler: Any,
        *,
        stop_event: asyncio.Event | None = ...,
        max_wait: float = ...,
    ) -> None:
        """Async receive loop with graceful shutdown on *stop_event*."""
        ...
