# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The asyncio TCP implementation of `StreamConnectorInterface`."""

from __future__ import annotations

import asyncio

from vibey.infrastructure.engine.services.interfaces.stream_connector_interface import (
    StreamConnectorInterface,
)


class StreamConnector(StreamConnectorInterface):
    async def open(
        self, host: str, port: int, *, timeout: float
    ) -> tuple[asyncio.StreamReader, asyncio.StreamWriter]:
        return await asyncio.wait_for(asyncio.open_connection(host, port), timeout)
