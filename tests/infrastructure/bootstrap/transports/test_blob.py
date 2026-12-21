# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""BlobHandler tests."""

from __future__ import annotations

import logging
from unittest.mock import MagicMock

from vibey.infrastructure.bootstrap.controllers.blob_handler import BlobHandler


def _record(msg: str = "hi") -> logging.LogRecord:
    return logging.LogRecord("svc", logging.INFO, __file__, 1, msg, None, None)


def test_ship_append_mode() -> None:
    container = MagicMock()
    blob_client = MagicMock()
    container.get_blob_client.return_value = blob_client
    h = BlobHandler(container_client=container, flush_interval=3600.0, batch_size=1000)
    try:
        h.emit(_record())
        h.flush()
    finally:
        h.close()
    blob_client.append_block.assert_called_once()


def test_make_factory_returns_none_without_container() -> None:
    assert BlobHandler.make_blob_handler() is None


def test_append_mode_reuses_the_client_within_a_window_and_renews_it_across_windows() -> None:
    container = MagicMock()
    first, second = MagicMock(), MagicMock()
    container.get_blob_client.side_effect = [first, second]
    h = BlobHandler(container_client=container, flush_interval=3600.0, batch_size=1000)
    try:
        window = {"key": "09"}
        h._window_key = lambda: window["key"]  # type: ignore[method-assign]
        h._ship_append(b"one")
        h._ship_append(b"two")
        assert container.get_blob_client.call_count == 1
        assert first.append_block.call_count == 2

        window["key"] = "10"
        h._ship_append(b"three")
        assert container.get_blob_client.call_count == 2
        second.append_block.assert_called_once()
    finally:
        h.close()
