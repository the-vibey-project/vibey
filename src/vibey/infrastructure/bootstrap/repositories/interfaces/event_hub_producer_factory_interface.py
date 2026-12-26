# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Builds the Event Hubs producer `EventHubsHandler` publishes through."""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class EventHubProducerFactoryInterface(Protocol):
    def create(self, fully_qualified_namespace: str, eventhub_name: str, credential: Any) -> Any:
        """A producer with `create_batch`, `send_batch` and `close`. A `credential` of
        None means the managed identity. An `ImportError` means the SDK is absent."""
        ...
