# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""BlobHandler tests."""

from __future__ import annotations

import logging

from tests.fakes.bootstrap_transports import InMemoryBlobService
from vibey.infrastructure.bootstrap.controllers.blob_handler import BlobHandler


def _record(msg: str = "hi") -> logging.LogRecord:
    return logging.LogRecord("svc", logging.INFO, __file__, 1, msg, None, None)


def test_ship_append_mode() -> None:
    service = InMemoryBlobService()
    h = BlobHandler(container_client=service, flush_interval=3600.0, batch_size=1000)
    try:
        h.emit(_record())
        h.flush()
    finally:
        h.close()
    (body,) = service.blobs.values()
    assert b'"hi"' in body


def test_make_factory_returns_none_without_container() -> None:
    assert BlobHandler.make_blob_handler() is None


def test_append_mode_reuses_the_client_within_a_window_and_renews_it_across_windows() -> None:
    service = InMemoryBlobService()
    h = BlobHandler(container_client=service, flush_interval=3600.0, batch_size=1000)
    try:
        window = {"key": "09"}
        h._window_key = lambda: window["key"]  # type: ignore[method-assign]
        h._ship_append(b"one")
        h._ship_append(b"two")
        assert len(service.clients) == 1

        window["key"] = "10"
        h._ship_append(b"three")
        assert len(service.clients) == 2
        assert sorted(service.blobs.values()) == [b"onetwo", b"three"]
    finally:
        h.close()
