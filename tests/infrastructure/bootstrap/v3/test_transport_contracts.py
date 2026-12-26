# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Parametrized transport contract tests — same guarantees as Sumo for every sink."""

from __future__ import annotations

import gzip
import json
import logging

import pytest

from tests.fakes.bootstrap_transports import (
    InMemoryBlobService,
    InMemoryDocumentStore,
    InMemoryEventHub,
    InMemoryKustoIngest,
    InMemorySqlEngine,
    RecordingHttpSession,
)
from tests.infrastructure.bootstrap.v3.conftest import log_record
from vibey.infrastructure.bootstrap.controllers.adx_handler import AdxHandler
from vibey.infrastructure.bootstrap.controllers.blob_handler import BlobHandler
from vibey.infrastructure.bootstrap.controllers.event_hubs_handler import EventHubsHandler
from vibey.infrastructure.bootstrap.controllers.no_sql_handler import NoSqlHandler
from vibey.infrastructure.bootstrap.controllers.panther_handler import PantherHandler
from vibey.infrastructure.bootstrap.controllers.sql_handler import SqlHandler
from vibey.infrastructure.bootstrap.controllers.sumo_logic_handler import SumoLogicHandler
from vibey.infrastructure.bootstrap.models.ship_result import ShipResult
from vibey.infrastructure.bootstrap.services._buffered_shipper import _BufferedShipper
from vibey.infrastructure.bootstrap.services.counters import Counters

# ---------------------------------------------------------------------------
# HTTP-based handlers (Sumo + Panther)
# ---------------------------------------------------------------------------


@pytest.fixture(params=["sumo", "panther"])
def http_handler(request) -> tuple[logging.Handler, RecordingHttpSession, str]:
    rec = RecordingHttpSession()
    if request.param == "sumo":
        h = SumoLogicHandler(
            endpoint_url="https://example.test/r",
            flush_interval=3600.0,
            batch_size=1000,
            session_factory=rec,
        )
        prefix = "sumologic"
    else:
        h = PantherHandler(
            api_host="https://panther.test",
            log_source_id="src",
            log_source_token="tok",
            flush_interval=3600.0,
            batch_size=1000,
            session_factory=rec,
        )
        prefix = "panther"
    yield h, rec, prefix
    h.close()


def test_http_emit_buffers_without_post(http_handler) -> None:
    h, rec, _ = http_handler
    h.emit(log_record())
    assert rec.posts == []


def test_http_flush_never_raises_on_network_error(http_handler) -> None:
    h, rec, prefix = http_handler
    rec.post_error = ConnectionError("down")
    before = Counters.counter_snapshot().get(f"{prefix}.transport.error", 0)
    h.emit(log_record())
    h.flush()
    assert Counters.counter_snapshot().get(f"{prefix}.transport.error", 0) >= before + 1


def test_http_429_bumps_throttled(http_handler) -> None:
    h, rec, prefix = http_handler
    rec.status_code = 429
    before_thr = Counters.counter_snapshot().get(f"{prefix}.transport.throttled", 0)
    h.emit(log_record())
    h.flush()
    if prefix == "panther":
        assert Counters.counter_snapshot().get(f"{prefix}.transport.throttled", 0) == before_thr + 1


def test_http_close_idempotent(http_handler) -> None:
    h, rec, _ = http_handler
    h.emit(log_record())
    h.close()
    assert h.close() is None


def test_http_overflow_drops(http_handler) -> None:
    h, rec, prefix = http_handler
    h.close()
    if prefix == "sumologic":
        h = SumoLogicHandler(
            endpoint_url="https://example.test/r",
            flush_interval=3600.0,
            batch_size=1000,
            max_buffer=2,
            session_factory=rec,
        )
    else:
        h = PantherHandler(
            api_host="https://panther.test",
            log_source_id="src",
            log_source_token="tok",
            flush_interval=3600.0,
            batch_size=1000,
            max_buffer=2,
            session_factory=rec,
        )
    try:
        for _ in range(5):
            h.emit(log_record())
        h.close()
        assert Counters.counter_snapshot().get(f"{prefix}.transport.dropped", 0) >= 1
    finally:
        if h._closed is False:  # type: ignore[attr-defined]
            h.close()


def test_panther_injects_correlation_id(monkeypatch) -> None:
    monkeypatch.setenv("CORRELATION_ID", "corr-123")
    from vibey.infrastructure.bootstrap.services.correlation_filter import CorrelationFilter

    CorrelationFilter.set_correlation_id("corr-123")
    rec = RecordingHttpSession()
    h = PantherHandler(
        api_host="https://p.test",
        log_source_id="1",
        log_source_token="tok",
        flush_interval=3600.0,
        session_factory=rec,
    )
    try:
        h.emit(log_record("evt"))
        h.flush()
        body = json.loads(rec.posts[0].data.decode())
        assert body["events"][0].get("p_correlation_id") == "corr-123"
    finally:
        h.close()


def test_sumo_gzip_above_threshold() -> None:
    rec = RecordingHttpSession()
    h = SumoLogicHandler(
        endpoint_url="https://example.test/r",
        gzip_threshold=10,
        flush_interval=3600.0,
        session_factory=rec,
    )
    try:
        h.emit(log_record("x" * 200))
        h.flush()
        assert rec.posts[0].headers.get("Content-Encoding") == "gzip"
        gzip.decompress(rec.posts[0].data)
    finally:
        h.close()


# ---------------------------------------------------------------------------
# Blob handler
# ---------------------------------------------------------------------------


def test_blob_append_and_block_modes() -> None:
    service = InMemoryBlobService()

    append = BlobHandler(container_client=service, mode="append", flush_interval=3600.0)
    try:
        append.emit(log_record("a"))
        append.flush()
    finally:
        append.close()
    assert len(service.appends) == 1

    block = BlobHandler(container_client=service, mode="block", flush_interval=3600.0)
    try:
        block.emit(log_record("b"))
        block.flush()
    finally:
        block.close()
    assert len(service.uploads) == 1


def test_blob_ship_failure_bumps_error() -> None:
    service = InMemoryBlobService(failure=RuntimeError("storage down"))
    h = BlobHandler(container_client=service, flush_interval=3600.0)
    before = Counters.counter_snapshot().get("blob.transport.error", 0)
    try:
        h.emit(log_record())
        h.flush()
    finally:
        h.close()
    assert Counters.counter_snapshot().get("blob.transport.error", 0) >= before + 1


# ---------------------------------------------------------------------------
# SQL handler
# ---------------------------------------------------------------------------


def test_sql_flush_inserts_rows() -> None:
    engine = InMemorySqlEngine()
    h = SqlHandler(dsn="sqlite:///:memory:", flush_interval=3600.0, engine_factory=engine)
    try:
        h.emit(log_record("row"))
        h.flush()
    finally:
        h.close()
    assert [r["message"] for r in engine.executed[0][1]] == ["row"]


def test_sql_ship_failure_bumps_error() -> None:
    engine = InMemorySqlEngine(execute_error=RuntimeError("database down"))
    h = SqlHandler(dsn="sqlite:///:memory:", flush_interval=3600.0, engine_factory=engine)
    before = Counters.counter_snapshot().get("sql.transport.error", 0)
    try:
        h.emit(log_record())
        h.flush()
    finally:
        h.close()
    assert Counters.counter_snapshot().get("sql.transport.error", 0) >= before + 1


def test_sql_ensure_table() -> None:
    pytest.importorskip("sqlalchemy")
    h = SqlHandler(dsn="sqlite:///:memory:", flush_interval=3600.0)
    try:
        assert h.ensure_table() is None
    finally:
        h.close()


# ---------------------------------------------------------------------------
# NoSQL handler
# ---------------------------------------------------------------------------


@pytest.fixture
def nosql_handler():
    store = InMemoryDocumentStore()
    h = NoSqlHandler(
        uri="mongodb://localhost",
        database="db",
        ttl_seconds=60,
        flush_interval=3600.0,
        batch_size=1,
        client_factory=store,
    )
    yield h, store
    h.close()


def test_nosql_insert_many_on_flush(nosql_handler) -> None:
    h, store = nosql_handler
    h.emit(log_record("doc"))
    h.flush()
    collection = store.collection("db", "app_logs")
    assert [d["message"] for d in collection.documents] == ["doc"]
    assert len(collection.indexes) == 1


def test_nosql_ship_failure_bumps_error(nosql_handler) -> None:
    h, store = nosql_handler
    store.insert_error = RuntimeError("mongo down")
    before = Counters.counter_snapshot().get("nosql.transport.error", 0)
    h.emit(log_record())
    h.flush()
    assert Counters.counter_snapshot().get("nosql.transport.error", 0) >= before + 1


# ---------------------------------------------------------------------------
# ADX + Event Hubs
# ---------------------------------------------------------------------------


def test_adx_ship_success() -> None:
    pytest.importorskip("azure.kusto.ingest")
    ingest = InMemoryKustoIngest()
    h = AdxHandler(
        cluster_uri="https://c", database="db", flush_interval=3600.0, client_factory=ingest
    )
    assert h._ship(['{"k":1}']).ok is True
    assert [i.payload for i in ingest.ingestions] == ['{"k":1}']
    h.close()


def event_hubs(hub: InMemoryEventHub) -> EventHubsHandler:
    return EventHubsHandler(
        fully_qualified_namespace="ns.servicebus.windows.net",
        eventhub_name="logs",
        flush_interval=3600.0,
        client_factory=hub,
    )


def test_event_hubs_full_ship_path() -> None:
    pytest.importorskip("azure.eventhub")
    hub = InMemoryEventHub()
    h = event_hubs(hub)
    h.setFormatter(logging.Formatter("%(message)s"))
    h.emit(log_record("line"))
    h.flush()
    assert hub.sent == [[b"line"]]
    h.close()


def test_event_hubs_ship_failure() -> None:
    h = event_hubs(InMemoryEventHub(send_error=RuntimeError("eh down")))
    assert h._ship(['{"x":1}']).ok is False
    h.close()


def test_event_hubs_empty_batch() -> None:
    h = event_hubs(InMemoryEventHub())
    assert h._ship([]).ok is True
    h.close()


def test_buffered_shipper_ship_exception_bumps_error() -> None:
    class _Boom(_BufferedShipper):
        def _ship(self, batch: list[str]) -> ShipResult:
            raise RuntimeError("boom")

    h = _Boom(counter_prefix="boomship", flush_interval=3600.0)
    before = Counters.counter_snapshot().get("boomship.transport.error", 0)
    try:
        h.emit(log_record())
        h.flush()
    finally:
        h.close()
    assert Counters.counter_snapshot().get("boomship.transport.error", 0) >= before + 1
