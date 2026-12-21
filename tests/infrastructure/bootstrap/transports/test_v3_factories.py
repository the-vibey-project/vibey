# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Extended transport coverage tests."""

from __future__ import annotations

import logging

import pytest

from vibey.infrastructure.bootstrap.controllers.no_sql_handler import NoSqlHandler
from vibey.infrastructure.bootstrap.controllers.sql_handler import SqlHandler
from vibey.infrastructure.bootstrap.services.panther import Panther


def test_validate_identifier_rejects_bad_names() -> None:
    with pytest.raises(ValueError):
        SqlHandler._validate_identifier("bad-name")


def test_make_panther_from_env(monkeypatch) -> None:
    monkeypatch.setenv("PANTHER_API_HOST", "https://p.test")
    monkeypatch.setenv("PANTHER_LOG_SOURCE_ID", "1")
    monkeypatch.setenv("PANTHER_LOG_SOURCE_TOKEN", "tok")
    h = Panther.make_panther_handler()
    assert h is not None
    h.close()


def test_make_sql_sqlite(monkeypatch) -> None:
    pytest.importorskip("sqlalchemy")
    monkeypatch.setenv("SQL_LOG_DSN", "sqlite:///:memory:")
    h = SqlHandler.make_sql_handler()
    assert h is not None
    h.emit(logging.LogRecord("x", logging.INFO, __file__, 1, "m", None, None))
    h.flush()
    h.close()


def test_make_nosql_missing_database(monkeypatch) -> None:
    monkeypatch.setenv("NOSQL_LOG_URI", "mongodb://localhost")
    monkeypatch.delenv("NOSQL_LOG_DATABASE", raising=False)
    assert NoSqlHandler.make_nosql_handler() is None
