# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""SqlHandler tests."""

from __future__ import annotations

import logging

from tests.fakes.bootstrap_transports import InMemorySqlEngine
from vibey.infrastructure.bootstrap.controllers.sql_handler import SqlHandler


def _record(msg: str = "hi") -> logging.LogRecord:
    return logging.LogRecord("svc", logging.INFO, __file__, 1, msg, None, None)


def test_flush_inserts_rows() -> None:
    engine = InMemorySqlEngine()
    h = SqlHandler(
        dsn="sqlite:///:memory:", flush_interval=3600.0, batch_size=1000, engine_factory=engine
    )
    try:
        h.emit(_record())
        h.flush()
    finally:
        h.close()
    ((statement, rows),) = engine.executed
    assert statement.startswith("INSERT INTO app_logs")
    assert [r["message"] for r in rows] == ["hi"]


def test_make_factory_returns_none_without_dsn() -> None:
    assert SqlHandler.make_sql_handler() is None
