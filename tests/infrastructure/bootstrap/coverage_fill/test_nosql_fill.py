# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The NoSqlHandler paths a happy-path flush never reaches.

A logging transport is judged by what it does when things go wrong: it must lose the
record rather than the process. Every test here breaks something on purpose.
"""

from __future__ import annotations

import json
import logging

import mongomock
import pytest

from tests.fakes.bootstrap_transports import InMemoryDocumentStore
from vibey.infrastructure.bootstrap.controllers.no_sql_handler import NoSqlHandler
from vibey.infrastructure.bootstrap.repositories.document_client_factory import (
    DocumentClientFactory,
)
from vibey.infrastructure.bootstrap.services.counters import Counters


def record(msg: str = "hi", args=None, **extra) -> logging.LogRecord:
    rec = logging.LogRecord("svc", logging.INFO, __file__, 1, msg, args, None)
    for key, value in extra.items():
        setattr(rec, key, value)
    return rec


def nosql(store: InMemoryDocumentStore, **kw) -> NoSqlHandler:
    kw.setdefault("flush_interval", 3600.0)
    return NoSqlHandler(uri="mongodb://x", database="logs", client_factory=store, **kw)


@pytest.fixture
def handler():
    """A handler over an in-memory store, with the flush thread effectively parked."""
    store = InMemoryDocumentStore()
    h = nosql(store, batch_size=1000)
    try:
        yield h, store.collection("logs", "app_logs"), store
    finally:
        h.close()


def test_a_full_buffer_drops_the_oldest_record_and_counts_it(handler):
    h, _, _ = handler
    Counters._reset_counters()
    h._buffer.clear()
    h._buffer = type(h._buffer)(maxlen=2)
    for i in range(4):
        h.emit(record(f"m{i}"))
    assert Counters.counter_snapshot()["nosql.transport.dropped"] == 2
    assert len(h._buffer) == 2


def test_an_unserialisable_record_is_handled_not_raised(handler, capsys):
    h, _, _ = handler
    h.emit(record("%d", args=("not a number",)))
    assert "--- Logging error ---" in capsys.readouterr().err
    assert not h._buffer


def test_close_survives_a_client_that_refuses_to_close():
    store = InMemoryDocumentStore(close_error=RuntimeError("connection already gone"))
    nosql(store).close()  # must not raise
    assert store.closed == 1


def test_ship_discards_unparsable_lines_and_ships_the_rest(handler):
    h, collection, _ = handler
    result = h._ship(["{not json", json.dumps({"ts": "2024-01-02T03:04:05+00:00", "m": 1})])
    assert result.ok and result.count == 1
    docs = collection.documents
    assert docs[0]["ts"].year == 2024  # the ISO string became a real datetime


def test_a_batch_of_nothing_but_junk_ships_nothing(handler):
    h, collection, _ = handler
    result = h._ship(["{not json", "also not json"])
    assert result.ok and result.count == 0
    assert collection.documents == []


def test_a_failed_insert_is_reported_not_raised(handler):
    h, _, store = handler
    store.insert_error = RuntimeError("cosmos said no")
    result = h._ship([json.dumps({"m": 1})])
    assert result.ok is False and result.count == 0


@pytest.mark.parametrize("rejection", [None, RuntimeError("no index for you")])
def test_the_ttl_index_is_asked_for_once(rejection):
    store = InMemoryDocumentStore(index_error=rejection)
    h = nosql(store, ttl_seconds=60)
    try:
        h._ship([json.dumps({"m": 1})])
        h._ship([json.dumps({"m": 2})])
    finally:
        h.close()
    collection = store.collection("logs", "app_logs")
    assert [i["expireAfterSeconds"] for i in collection.indexes] == [60]
    assert len(collection.documents) == 2


def test_extra_attributes_are_carried_across_and_stringified(handler):
    h, _, _ = handler
    doc = h._record_to_doc(record("hi", tenant="acme", attempt=3, payload={"a": 1}))
    assert doc["extra"]["tenant"] == "acme"
    assert doc["extra"]["attempt"] == 3
    assert doc["extra"]["payload"] == "{'a': 1}"  # not JSON-able, so str()
    assert "_private" not in doc["extra"]


def test_a_record_with_nothing_extra_gets_no_extra_key(handler):
    h, _, _ = handler
    assert "extra" not in h._record_to_doc(record())


class MongoMockClients(DocumentClientFactory):
    """`mongomock` behind the factory seam: a second implementation of the driver."""

    def create(self, uri, connect_timeout_ms):
        return mongomock.MongoClient()


def test_the_handler_writes_to_the_named_database_and_collection():
    h = NoSqlHandler(
        uri="mongodb://server",
        database="logs",
        collection="audit",
        flush_interval=3600.0,
        client_factory=MongoMockClients(),
    )
    try:
        assert h._collection.name == "audit"
        assert h._collection.database.name == "logs"
    finally:
        h.close()


def test_the_default_factory_builds_a_pymongo_client():
    client = DocumentClientFactory().create("mongodb://127.0.0.1:1", 1)
    try:
        assert client.options.server_selection_timeout == 0.001
    finally:
        client.close()


class TestTheFactory:
    def test_without_a_uri_there_is_no_handler(self):
        assert NoSqlHandler.make_nosql_handler() is None

    def test_a_uri_without_a_database_is_refused(self, monkeypatch):
        monkeypatch.setenv("NOSQL_LOG_URI", "mongodb://x")
        assert NoSqlHandler.make_nosql_handler() is None

    def test_a_configured_transport_is_built(self, monkeypatch):
        monkeypatch.setenv("NOSQL_LOG_URI", "mongodb://x")
        monkeypatch.setenv("NOSQL_LOG_DATABASE", "logs")
        monkeypatch.setenv("NOSQL_LOG_COLLECTION", "audit")
        monkeypatch.setenv("NOSQL_LOG_TTL_SECONDS", "90")
        monkeypatch.setenv("NOSQL_LOG_BATCH_SIZE", "7")
        monkeypatch.setenv("NOSQL_LOG_FLUSH_INTERVAL", "3600")
        monkeypatch.setenv("NOSQL_LOG_MAX_BUFFER", "11")
        monkeypatch.setenv("NOSQL_LOG_CONNECT_TIMEOUT_MS", "250")
        store = InMemoryDocumentStore()
        h = NoSqlHandler.make_nosql_handler(client_factory=store)
        assert store.created == [("mongodb://x", 250)]
        assert isinstance(h, NoSqlHandler)
        try:
            assert (h.collection_name, h.ttl_seconds, h.batch_size) == ("audit", 90, 7)
            assert (h.connect_timeout_ms, h._buffer.maxlen) == (250, 11)
        finally:
            h.close()

    def test_a_nonsense_ttl_warns_and_disables_the_index(self, monkeypatch, caplog):
        monkeypatch.setenv("NOSQL_LOG_URI", "mongodb://x")
        monkeypatch.setenv("NOSQL_LOG_DATABASE", "logs")
        monkeypatch.setenv("NOSQL_LOG_TTL_SECONDS", "forever")
        monkeypatch.setenv("NOSQL_LOG_FLUSH_INTERVAL", "3600")
        with caplog.at_level(logging.WARNING):
            h = NoSqlHandler.make_nosql_handler(client_factory=InMemoryDocumentStore())
        try:
            assert h.ttl_seconds is None
            assert "not a valid integer" in caplog.text
        finally:
            h.close()

    def test_without_pymongo_the_transport_disables_itself(self, monkeypatch):
        monkeypatch.setenv("NOSQL_LOG_URI", "mongodb://x")
        monkeypatch.setenv("NOSQL_LOG_DATABASE", "logs")
        store = InMemoryDocumentStore(construction_error=ImportError("no pymongo"))
        assert NoSqlHandler.make_nosql_handler(client_factory=store) is None


@pytest.mark.parametrize("raw, expected", [(None, 200), ("", 200), ("12", 12), ("lots", 200)])
def test_int_env_falls_back_on_anything_it_cannot_parse(monkeypatch, raw, expected):
    if raw is None:
        monkeypatch.delenv("X_INT", raising=False)
    else:
        monkeypatch.setenv("X_INT", raw)
    assert NoSqlHandler._int_env("X_INT", 200) == expected


@pytest.mark.parametrize("raw, expected", [(None, 5.0), ("", 5.0), ("1.5", 1.5), ("soon", 5.0)])
def test_float_env_falls_back_on_anything_it_cannot_parse(monkeypatch, raw, expected):
    if raw is None:
        monkeypatch.delenv("X_FLOAT", raising=False)
    else:
        monkeypatch.setenv("X_FLOAT", raw)
    assert NoSqlHandler._float_env("X_FLOAT", 5.0) == expected


def test_a_full_batch_wakes_the_flush_thread_immediately():
    h = nosql(InMemoryDocumentStore(), batch_size=2)
    try:
        h._flush_now.clear()
        h.emit(record("one"))
        assert not h._flush_now.is_set()  # below the batch size: wait for the interval
        h.emit(record("two"))
        assert h._flush_now.is_set()  # at it: ship now rather than in an hour
    finally:
        h.close()


def test_an_attribute_that_cannot_even_be_stringified_is_dropped_not_fatal(handler):
    h, _, _ = handler

    class Unprintable:
        def __str__(self) -> str:
            raise RuntimeError("I refuse")

    doc = h._record_to_doc(record("hi", good="kept", bad=Unprintable()))
    assert doc["extra"] == {"good": "kept"}
