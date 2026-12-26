# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Additional transport and module coverage."""

from __future__ import annotations

import logging

import pytest

from tests.fakes.bootstrap_transports import (
    InMemoryEventHub,
    InMemoryKustoIngest,
    RecordingHttpSession,
)
from vibey.infrastructure.bootstrap.controllers._counting_file_handler import _CountingFileHandler
from vibey.infrastructure.bootstrap.controllers.adx_handler import AdxHandler
from vibey.infrastructure.bootstrap.controllers.event_hubs_handler import EventHubsHandler
from vibey.infrastructure.bootstrap.services.panther import Panther
from vibey.infrastructure.bootstrap.services.panther_search_client import PantherSearchClient
from vibey.infrastructure.bootstrap.services.scaffold import Scaffold


def test_file_handler_time_rotation(tmp_path, monkeypatch) -> None:
    log_path = tmp_path / "app.jsonl"
    monkeypatch.setenv("FILE_LOG_PATH", str(log_path))
    monkeypatch.setenv("FILE_LOG_ROTATION", "time")
    handler = _CountingFileHandler.make_file_handler()
    assert handler is not None
    handler.close()


def test_panther_search_client(monkeypatch) -> None:
    monkeypatch.setenv("PANTHER_API_HOST", "https://p.test")
    monkeypatch.setenv("PANTHER_API_KEY", "key")
    session = RecordingHttpSession(body={"data": {"search": {"events": []}}})
    client = Panther.make_panther_search_client(session_factory=session)
    assert isinstance(client, PantherSearchClient)
    assert client.search("error") == []
    assert [p.url for p in session.posts] == ["https://p.test/graphql/v1"]
    client.close()


def test_adx_ship_with_kusto_fake() -> None:
    pytest.importorskip("azure.kusto.ingest")
    ingest = InMemoryKustoIngest()
    h = AdxHandler(
        cluster_uri="https://c", database="db", flush_interval=3600.0, client_factory=ingest
    )
    rec = logging.LogRecord("s", logging.INFO, __file__, 1, "m", None, None)
    h.setFormatter(logging.Formatter("%(message)s"))
    h.emit(rec)
    h.flush()
    assert [i.payload for i in ingest.ingestions] == ["m"]
    assert h.close() is None


def test_event_hubs_ship_batch() -> None:
    pytest.importorskip("azure.eventhub")
    hub = InMemoryEventHub()
    h = EventHubsHandler(
        fully_qualified_namespace="ns.servicebus.windows.net",
        eventhub_name="logs",
        flush_interval=3600.0,
        client_factory=hub,
    )
    assert h._ship(['{"msg":"x"}']).ok is True
    assert hub.sent == [[b'{"msg":"x"}']]
    h.close()


def test_scaffold_cli_list() -> None:
    assert Scaffold.main(["list"]) == 0
