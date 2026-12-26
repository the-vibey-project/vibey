# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Broad v3 integration-style unit tests for coverage."""

from __future__ import annotations

import logging

import pytest

from tests.fakes.bootstrap_transports import (
    InMemoryBlobService,
    InMemoryDocumentStore,
    InMemoryKustoIngest,
)
from vibey.infrastructure.bootstrap.controllers.adx_handler import AdxHandler
from vibey.infrastructure.bootstrap.controllers.blob_handler import BlobHandler
from vibey.infrastructure.bootstrap.controllers.http import Http
from vibey.infrastructure.bootstrap.controllers.no_sql_handler import NoSqlHandler


def test_build_session_returns_requests_session() -> None:
    session = Http.build_session()
    assert hasattr(session, "post")


def test_blob_block_mode() -> None:
    service = InMemoryBlobService()
    h = BlobHandler(container_client=service, mode="block", flush_interval=3600.0)
    try:
        rec = logging.LogRecord("s", logging.INFO, __file__, 1, "line", None, None)
        h.emit(rec)
        h.flush()
    finally:
        h.close()
    assert len(service.uploads) == 1


def test_nosql_with_ttl_index() -> None:
    store = InMemoryDocumentStore()
    h = NoSqlHandler(
        uri="mongodb://localhost",
        database="db",
        ttl_seconds=3600,
        flush_interval=3600.0,
        batch_size=1,
        client_factory=store,
    )
    try:
        h.emit(logging.LogRecord("s", logging.INFO, __file__, 1, "m", None, None))
        h.flush()
    finally:
        h.close()
    assert len(store.collection("db", "app_logs").indexes) == 1


def test_adx_ingest_stream() -> None:
    pytest.importorskip("azure.kusto.ingest")
    ingest = InMemoryKustoIngest()
    h = AdxHandler(
        cluster_uri="https://cluster",
        database="db",
        flush_interval=3600.0,
        client_factory=ingest,
    )
    h.setFormatter(logging.Formatter("%(message)s"))
    h.emit(logging.LogRecord("s", logging.INFO, __file__, 1, '{"a":1}', None, None))
    h.flush()
    assert [i.payload for i in ingest.ingestions] == ['{"a":1}']
    h.close()
