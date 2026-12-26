# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The production Event Hubs producer factory; the Azure SDK is imported on use."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from vibey.infrastructure.bootstrap.repositories.interfaces.event_hub_producer_factory_interface import (
    EventHubProducerFactoryInterface,
)
from vibey.infrastructure.bootstrap.services.identity import Identity


class EventHubProducerFactory(EventHubProducerFactoryInterface):
    def __init__(self, *, credential_builder: Callable[[], Any] | None = None) -> None:
        self._credential_builder = credential_builder or Identity.build_credential

    def create(self, fully_qualified_namespace: str, eventhub_name: str, credential: Any) -> Any:
        from azure.eventhub import EventHubProducerClient

        return EventHubProducerClient(
            fully_qualified_namespace=fully_qualified_namespace,
            eventhub_name=eventhub_name,
            credential=credential if credential is not None else self._credential_builder(),
        )
