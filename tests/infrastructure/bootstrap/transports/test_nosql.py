# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""NoSqlHandler tests."""

from __future__ import annotations

import logging
from unittest.mock import MagicMock, patch

from vibey.infrastructure.bootstrap.controllers.no_sql_handler import NoSqlHandler


def _record(msg: str = "hi") -> logging.LogRecord:
    return logging.LogRecord("svc", logging.INFO, __file__, 1, msg, None, None)


def test_flush_insert_many() -> None:
    collection = MagicMock()
    client = MagicMock()
    with patch(
        "vibey.infrastructure.bootstrap.controllers.no_sql_handler.NoSqlHandler._connect",
        return_value=(client, collection),
    ):
        h = NoSqlHandler(
            uri="mongodb://localhost",
            database="logs",
            flush_interval=3600.0,
            batch_size=1000,
        )
        try:
            h.emit(_record())
            h.flush()
        finally:
            h.close()
    collection.insert_many.assert_called_once()


def test_make_factory_returns_none_without_uri() -> None:
    assert NoSqlHandler.make_nosql_handler() is None
