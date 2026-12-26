# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Tests for adx and event_hubs transports."""

from __future__ import annotations

import logging

from tests.fakes.bootstrap_transports import InMemoryKustoIngest
from vibey.infrastructure.bootstrap.controllers.adx_handler import AdxHandler
from vibey.infrastructure.bootstrap.controllers.event_hubs_handler import EventHubsHandler


def _record(msg: str = "hi") -> logging.LogRecord:
    return logging.LogRecord("svc", logging.INFO, __file__, 1, msg, None, None)


def test_adx_ship_calls_ingest() -> None:
    ingest = InMemoryKustoIngest()
    h = AdxHandler(
        cluster_uri="https://cluster",
        database="db",
        flush_interval=3600.0,
        client_factory=ingest,
    )
    try:
        h.emit(_record())
        h.flush()
    finally:
        h.close()
    (sent,) = ingest.ingestions
    assert '"hi"' in sent.payload


def test_event_hubs_make_returns_none() -> None:
    assert EventHubsHandler.make_event_hubs_handler() is None
    assert AdxHandler.make_adx_handler() is None
