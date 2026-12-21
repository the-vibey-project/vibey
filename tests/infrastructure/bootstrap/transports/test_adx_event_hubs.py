# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Tests for adx and event_hubs transports."""

from __future__ import annotations

import logging
from unittest.mock import MagicMock, patch

from vibey.infrastructure.bootstrap.controllers.adx_handler import AdxHandler
from vibey.infrastructure.bootstrap.controllers.event_hubs_handler import EventHubsHandler
from vibey.infrastructure.bootstrap.models.ship_result import ShipResult


def _record(msg: str = "hi") -> logging.LogRecord:
    return logging.LogRecord("svc", logging.INFO, __file__, 1, msg, None, None)


def test_adx_ship_calls_ingest() -> None:
    h = AdxHandler(cluster_uri="https://cluster", database="db", flush_interval=3600.0)
    client = MagicMock()
    with patch.object(h, "_get_client", return_value=client):
        with patch.object(h, "_ship", return_value=ShipResult(ok=True, count=1)) as ship:
            try:
                h.emit(_record())
                h.flush()
            finally:
                h.close()
            ship.assert_called()


def test_event_hubs_make_returns_none() -> None:
    assert EventHubsHandler.make_event_hubs_handler() is None
    assert AdxHandler.make_adx_handler() is None
