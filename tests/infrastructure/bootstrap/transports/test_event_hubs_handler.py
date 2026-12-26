# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Event Hubs handler tests."""

from __future__ import annotations

import logging

from tests.fakes.bootstrap_transports import InMemoryEventHub
from vibey.infrastructure.bootstrap.controllers.event_hubs_handler import EventHubsHandler


def _record(msg: str = "hi") -> logging.LogRecord:
    return logging.LogRecord("svc", logging.INFO, __file__, 1, msg, None, None)


def test_event_hubs_handler_ship() -> None:
    hub = InMemoryEventHub()
    h = EventHubsHandler(
        fully_qualified_namespace="ns.servicebus.windows.net",
        eventhub_name="logs",
        flush_interval=3600.0,
        client_factory=hub,
    )
    try:
        h.emit(_record())
        h.flush()
    finally:
        h.close()
    ((body,),) = hub.sent
    assert b'"hi"' in body
