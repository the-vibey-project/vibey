# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import asyncio
import logging
import os
from collections.abc import Awaitable, Callable
from typing import Any

from vibey.infrastructure.bootstrap.services.interfaces.async_ext_interface import AsyncExtInterface


class AsyncExt(AsyncExtInterface):
    """Service Bus extensions — async consumer, replay guard, multi-queue router."""

    _logger = logging.getLogger(__name__)

    MessageHandler = Callable[[Any], Awaitable[None]]

    @staticmethod
    def service_bus_transport_type() -> str:
        """Return ``amqp`` or ``websocket`` from ``SERVICE_BUS_TRANSPORT_TYPE``."""
        mode = os.environ.get("SERVICE_BUS_TRANSPORT_TYPE", "amqp").lower()
        return "websocket" if mode == "websocket" else "amqp"

    @staticmethod
    async def run_async_consumer(
        client: Any,
        queue_name: str,
        handler: AsyncExt.MessageHandler,
        *,
        stop_event: asyncio.Event | None = None,
        max_wait: float = 5.0,
    ) -> None:
        """Async receive loop with graceful shutdown on *stop_event*."""
        receiver = client.get_queue_receiver(queue_name=queue_name)
        stop = stop_event or asyncio.Event()
        async with receiver:
            while not stop.is_set():
                messages = await receiver.receive_messages(max_wait_time=max_wait)
                for msg in messages:
                    if stop.is_set():
                        await receiver.abandon_message(msg)
                        break
                    try:
                        await handler(msg)
                        await receiver.complete_message(msg)
                    except Exception:
                        AsyncExt._logger.exception("async consumer handler failed")
                        await receiver.abandon_message(msg)
