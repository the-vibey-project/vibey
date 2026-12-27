# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Azure Event Hubs logging transport — hot-path live tail producer."""

from __future__ import annotations

import logging
from typing import Any

from vibey.infrastructure.bootstrap.controllers.interfaces.event_hubs_handler_interface import (
    EventHubsHandlerInterface,
)
from vibey.infrastructure.bootstrap.models.ship_result import ShipResult
from vibey.infrastructure.bootstrap.repositories.event_hub_producer_factory import (
    EventHubProducerFactory,
)
from vibey.infrastructure.bootstrap.repositories.interfaces.event_hub_producer_factory_interface import (
    EventHubProducerFactoryInterface,
)
from vibey.infrastructure.bootstrap.services._buffered_shipper import _BufferedShipper
from vibey.infrastructure.bootstrap.services.correlation_filter import CorrelationFilter
from vibey.infrastructure.bootstrap.services.counters import Counters
from vibey.infrastructure.bootstrap.services.failclose import Failclose
from vibey.infrastructure.bootstrap.services.json_log_formatter import JsonLogFormatter


class EventHubsHandler(_BufferedShipper, EventHubsHandlerInterface):
    """Buffered handler publishing log batches to Event Hubs."""

    _COUNTER_FLUSHES = "event_hubs.transport.flushes"

    _THREAD_NAME = "event-hubs-transport"

    def __init__(
        self,
        *,
        fully_qualified_namespace: str,
        eventhub_name: str,
        credential: Any = None,
        batch_size: int = 100,
        flush_interval: float = 5.0,
        max_buffer: int = 10_000,
        client_factory: EventHubProducerFactoryInterface | None = None,
    ) -> None:
        super().__init__(
            counter_prefix="event_hubs",
            batch_size=batch_size,
            flush_interval=flush_interval,
            max_buffer=max_buffer,
        )
        self._fqns = fully_qualified_namespace
        self._eventhub_name = eventhub_name
        self._credential = credential
        self._producer: Any = None
        self._client_factory = client_factory or EventHubProducerFactory()

        self.setFormatter(JsonLogFormatter())
        self.addFilter(CorrelationFilter())

    def _get_producer(self) -> Any:
        if self._producer is None:
            self._producer = self._client_factory.create(
                self._fqns, self._eventhub_name, self._credential
            )
        return self._producer

    def _on_close(self) -> None:
        try:
            if self._producer is not None:
                self._producer.close()
        except Exception:
            pass

    def _ship(self, batch: list[str]) -> ShipResult:
        if not batch:
            return ShipResult(ok=True, count=0)
        Counters.bump_counter(EventHubsHandler._COUNTER_FLUSHES)
        try:
            from azure.eventhub import EventData

            producer = self._get_producer()
            event_batch = producer.create_batch()
            for line in batch:
                event_batch.add(EventData(line.encode("utf-8")))
            producer.send_batch(event_batch)
            return ShipResult(ok=True, count=len(batch))
        except Exception:
            return ShipResult(ok=False, count=0)

    @classmethod
    def make_event_hubs_handler(cls) -> logging.Handler | None:
        fqns = Failclose.fail_open_env("EVENTHUB_FQNS")
        name = Failclose.fail_open_env("EVENTHUB_NAME")
        if not fqns or not name:
            return None
        try:
            return cls(
                fully_qualified_namespace=fqns,
                eventhub_name=name,
                batch_size=EventHubsHandler._int_env("EVENTHUB_BATCH_SIZE", 100),
                flush_interval=EventHubsHandler._float_env("EVENTHUB_FLUSH_INTERVAL", 5.0),
                max_buffer=EventHubsHandler._int_env("EVENTHUB_MAX_BUFFER", 10_000),
            )
        except ImportError:
            logging.getLogger(__name__).debug(
                "Event Hubs env set but [eventhubslog] extra not installed — disabled."
            )
            return None

    @staticmethod
    def _int_env(name: str, default: int) -> int:
        raw = Failclose.optional_env(name)
        try:
            return int(raw) if raw else default
        except ValueError:
            return default

    @staticmethod
    def _float_env(name: str, default: float) -> float:
        raw = Failclose.optional_env(name)
        try:
            return float(raw) if raw else default
        except ValueError:
            return default
