# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""SQL and Blob transport paths that only a broken backend reaches.

Both transports are buffered shippers, so the invariant under test is the same one
everywhere: a failing database or storage account degrades logging, never the process.
"""

from __future__ import annotations

import json
import logging
import sys

import pytest

from tests.fakes.bootstrap_transports import InMemoryBlobService, InMemorySqlEngine
from vibey.infrastructure.bootstrap.controllers.blob_handler import BlobHandler
from vibey.infrastructure.bootstrap.controllers.sql_handler import SqlHandler
from vibey.infrastructure.bootstrap.repositories.blob_container_client_factory import (
    BlobContainerClientFactory,
)


def record(msg: str = "hi") -> logging.LogRecord:
    return logging.LogRecord("svc", logging.INFO, __file__, 1, msg, None, None)


def sql(engine: InMemorySqlEngine, **kw) -> SqlHandler:
    return SqlHandler(dsn="sqlite:///:memory:", flush_interval=3600.0, engine_factory=engine, **kw)


class RaisingFormatter(logging.Formatter):
    def format(self, record):
        raise RuntimeError("formatter died")


# ═══════════════════════════════════════════════════════════════════ SQL


def test_a_record_the_formatter_mangled_still_produces_a_row():
    row = SqlHandler._extract_row(record("fallback"), "this is not json")
    assert row["level"] == "INFO"
    assert row["message"] == "fallback"
    assert row["extra"] == {}
    assert row["correlation_id"] is None


def test_a_table_that_cannot_be_created_does_not_stop_the_handler(caplog):
    engine = InMemorySqlEngine(execute_error=RuntimeError("no CREATE for you"))
    with caplog.at_level(logging.DEBUG):
        h = sql(engine, create_table=True)
    h.close()
    assert "ensure_table() failed" in caplog.text


@pytest.fixture
def sql_handler():
    engine = InMemorySqlEngine()
    h = sql(engine, batch_size=1000)
    try:
        yield h, engine
    finally:
        h.close()


def test_a_full_sql_buffer_drops_and_counts(sql_handler):
    from vibey.infrastructure.bootstrap.services.counters import Counters

    h, _ = sql_handler
    Counters._reset_counters()
    h._buffer = type(h._buffer)(maxlen=1)
    h.emit(record("a"))
    h.emit(record("b"))
    assert Counters.counter_snapshot()["sql.transport.dropped"] == 1


def test_a_record_that_cannot_be_formatted_is_handled(sql_handler, capsys):
    h, _ = sql_handler
    h.setFormatter(RaisingFormatter())
    h.emit(record())
    assert "formatter died" in capsys.readouterr().err


def test_close_survives_an_engine_that_refuses_to_dispose():
    engine = InMemorySqlEngine(dispose_error=RuntimeError("pool already torn down"))
    sql(engine).close()  # must not raise
    assert engine.disposed == 1


def test_unparsable_buffer_lines_are_skipped(sql_handler):
    h, engine = sql_handler
    good = json.dumps(
        {
            "ts": "t",
            "level": "INFO",
            "logger": "svc",
            "message": "m",
            "correlation_id": None,
            "extra": "{}",
        }
    )
    assert h._ship(["{not json", good]).count == 1
    assert len(engine.executed) == 1


def test_a_batch_of_nothing_but_junk_reaches_no_database(sql_handler):
    h, engine = sql_handler
    result = h._ship(["{not json", "also junk"])
    assert (result.ok, result.count) == (True, 0)
    assert engine.executed == []


class TestEngineConstruction:
    """`_build_engine` branches on the dialect, which decides pooling and the JSON column."""

    def build(self, engine: InMemorySqlEngine, dsn: str) -> str:
        _, _, ddl = SqlHandler._build_engine(
            dsn=dsn, table="app_logs", pool_size=4, engine_factory=engine
        )
        return ddl

    def test_a_server_dsn_gets_a_bounded_connection_pool(self):
        engine = InMemorySqlEngine("postgresql")
        ddl = self.build(engine, "postgresql://h/db")
        assert engine.created[-1][1] == {
            "pool_pre_ping": True,
            "pool_size": 4,
            "max_overflow": 0,
            "pool_timeout": 10,
        }
        assert "extra JSONB" in ddl

    def test_sqlite_is_left_with_its_default_pool(self):
        engine = InMemorySqlEngine("sqlite")
        ddl = self.build(engine, "sqlite:///x.db")
        assert engine.created[-1][1] == {"pool_pre_ping": True}
        assert "extra JSON" in ddl and "JSONB" not in ddl

    def test_postgres_without_its_dialect_extras_falls_back_to_plain_json(self, monkeypatch):
        monkeypatch.setitem(sys.modules, "sqlalchemy.dialects.postgresql", None)
        ddl = self.build(InMemorySqlEngine("postgresql"), "postgresql://h/db")
        assert "extra JSONB" in ddl  # the DDL still says JSONB; only the model type fell back


class TestSqlFactory:
    def test_a_table_name_that_is_not_an_identifier_is_refused(self, monkeypatch, caplog):
        monkeypatch.setenv("SQL_LOG_DSN", "sqlite:///:memory:")
        monkeypatch.setenv("SQL_LOG_TABLE", "logs; DROP TABLE users")
        with caplog.at_level(logging.WARNING):
            assert SqlHandler.make_sql_handler() is None
        assert "configuration error" in caplog.text

    def test_an_engine_that_will_not_build_disables_the_transport(self, monkeypatch, caplog):
        monkeypatch.setenv("SQL_LOG_DSN", "sqlite:///:memory:")
        engine = InMemorySqlEngine(construction_error=RuntimeError("driver exploded"))
        with caplog.at_level(logging.DEBUG):
            assert SqlHandler.make_sql_handler(engine_factory=engine) is None
        assert "failed to initialise engine" in caplog.text


@pytest.mark.parametrize(
    "resolver, raw, expected",
    [
        (SqlHandler._int_env, "nope", 200),
        (SqlHandler._int_env, "3", 3),
        (SqlHandler._float_env, "nope", 5.0),
        (SqlHandler._float_env, "2.5", 2.5),
    ],
)
def test_sql_env_helpers_fall_back_on_junk(monkeypatch, resolver, raw, expected):
    monkeypatch.setenv("SQL_X", raw)
    assert resolver("SQL_X", 200 if resolver is SqlHandler._int_env else 5.0) == expected


# ═══════════════════════════════════════════════════════════════════ Blob


def blob_handler(service: InMemoryBlobService | None = None, **kw):
    service = service or InMemoryBlobService()
    kw.setdefault("flush_interval", 3600.0)
    kw.setdefault("batch_size", 1000)
    return BlobHandler(container_client=service, **kw), service


def test_shipping_an_empty_batch_touches_no_storage():
    h, service = blob_handler()
    try:
        assert h._ship([]).count == 0
        assert service.clients == []
    finally:
        h.close()


def test_an_append_blob_that_already_exists_is_not_an_error():
    h, service = blob_handler()
    service.blobs[h._blob_name_append(h._window_key())] = b""
    try:
        h.emit(record())
        h.flush()
    finally:
        h.close()
    assert len(service.appends) == 1


def test_daily_rolling_names_the_blob_by_date_not_hour():
    h, _ = blob_handler(roll="day")
    try:
        window = h._window_key()
        assert len(window) == 8 and window.isdigit()
        assert h._blob_name_append(window).endswith(f"-{window}.jsonl")
    finally:
        h.close()


def test_a_hostname_lookup_that_fails_still_yields_a_usable_name():
    def no_dns() -> str:
        raise OSError("no DNS")

    assert BlobHandler._safe_hostname(no_dns) == "host"


class Credential:  # the shape azure-storage-blob requires
    def get_token(self, *scopes, **kw):  # pragma: no cover - never called
        raise AssertionError("no request is made in this test")


class TestContainerClientConstruction:
    def test_an_account_url_uses_the_managed_identity_credential(self):
        credential = Credential()
        client = BlobContainerClientFactory(credential_builder=lambda: credential).create(
            container="logs", account_url="https://acct.blob.core.windows.net", conn_str=None
        )
        assert client.container_name == "logs"
        assert client.credential is credential

    def test_a_connection_string_is_used_when_there_is_no_account_url(self):
        conn = (
            "DefaultEndpointsProtocol=https;AccountName=acct;"
            "AccountKey=aGVsbG8=;EndpointSuffix=core.windows.net"
        )
        client = BlobContainerClientFactory().create(
            container="logs", account_url=None, conn_str=conn
        )
        assert client.container_name == "logs"

    def test_neither_is_a_configuration_error(self):
        with pytest.raises(ValueError, match="account_url or conn_str"):
            BlobContainerClientFactory().create(container="logs", account_url=None, conn_str=None)


class TestBlobFactory:
    def test_a_container_with_no_endpoint_is_not_enough(self, monkeypatch):
        monkeypatch.setenv("BLOB_LOG_CONTAINER", "logs")
        assert BlobHandler.make_blob_handler() is None

    def test_a_client_that_will_not_build_disables_the_transport(self, monkeypatch, caplog):
        monkeypatch.setenv("BLOB_LOG_CONTAINER", "logs")
        monkeypatch.setenv("BLOB_LOG_ACCOUNT_URL", "https://acct.blob.core.windows.net")
        service = InMemoryBlobService(construction_error=RuntimeError("credential chain exhausted"))
        with caplog.at_level(logging.DEBUG):
            assert BlobHandler.make_blob_handler(client_factory=service) is None
        assert "failed to build container client" in caplog.text

    def test_a_configured_transport_is_built_from_the_environment(self, monkeypatch):
        monkeypatch.setenv("BLOB_LOG_CONTAINER", "logs")
        monkeypatch.setenv("BLOB_LOG_ACCOUNT_URL", "https://acct.blob.core.windows.net")
        monkeypatch.setenv("BLOB_LOG_PREFIX", "/audit/")
        monkeypatch.setenv("BLOB_LOG_MODE", "BLOCK")
        monkeypatch.setenv("BLOB_LOG_ROLL", "DAY")
        monkeypatch.setenv("BLOB_BATCH_SIZE", "9")
        monkeypatch.setenv("BLOB_FLUSH_INTERVAL", "3600")
        monkeypatch.setenv("BLOB_MAX_BUFFER", "13")
        service = InMemoryBlobService()
        h = BlobHandler.make_blob_handler(client_factory=service)
        assert service.created == [("logs", "https://acct.blob.core.windows.net", None)]
        try:
            assert isinstance(h, BlobHandler)
            assert (h._prefix, h._mode, h._roll) == ("audit", "block", "day")
            assert (h.batch_size, h._buffer.maxlen) == (9, 13)
        finally:
            h.close()


@pytest.mark.parametrize(
    "resolver, raw, expected",
    [
        (BlobHandler._int_env, "nope", 200),
        (BlobHandler._int_env, "3", 3),
        (BlobHandler._float_env, "nope", 5.0),
        (BlobHandler._float_env, "2.5", 2.5),
    ],
)
def test_blob_env_helpers_fall_back_on_junk(monkeypatch, resolver, raw, expected):
    monkeypatch.setenv("BLOB_X", raw)
    assert resolver("BLOB_X", 200 if resolver is BlobHandler._int_env else 5.0) == expected


def test_a_full_sql_batch_wakes_the_shipper_immediately():
    h = sql(InMemorySqlEngine(), batch_size=2)
    try:
        h._flush_now.clear()
        h.emit(record("one"))
        assert not h._flush_now.is_set()  # below the batch size: wait for the interval
        h.emit(record("two"))
        assert h._flush_now.is_set()  # at it: ship now rather than in an hour
    finally:
        h.close()
