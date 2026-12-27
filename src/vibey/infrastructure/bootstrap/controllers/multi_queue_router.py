# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from typing import Any

from vibey.infrastructure.bootstrap.controllers.interfaces.multi_queue_router_interface import (
    MultiQueueRouterInterface,
)


class MultiQueueRouter(MultiQueueRouterInterface):
    """Route sends to named queues."""

    def __init__(self, client: Any) -> None:
        self._client = client
        self._senders: dict[str, Any] = {}

    def send(self, queue: str, body: bytes | str, **kwargs: Any) -> None:
        if queue not in self._senders:
            self._senders[queue] = self._client.get_queue_sender(queue_name=queue)
        sender = self._senders[queue]
        from azure.servicebus import ServiceBusMessage  # type: ignore[import-untyped]

        message = ServiceBusMessage(body if isinstance(body, (bytes, str)) else str(body))
        sender.send_messages(message, **kwargs)
