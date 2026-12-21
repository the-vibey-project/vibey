# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Every v3 factory must soft no-op (return None) when misconfigured."""

from __future__ import annotations

import pytest

from vibey.infrastructure.bootstrap.controllers._counting_file_handler import _CountingFileHandler
from vibey.infrastructure.bootstrap.controllers.adx_handler import AdxHandler
from vibey.infrastructure.bootstrap.controllers.blob_handler import BlobHandler
from vibey.infrastructure.bootstrap.controllers.event_hubs_handler import EventHubsHandler
from vibey.infrastructure.bootstrap.controllers.no_sql_handler import NoSqlHandler
from vibey.infrastructure.bootstrap.controllers.sql_handler import SqlHandler
from vibey.infrastructure.bootstrap.services.panther import Panther


@pytest.mark.parametrize(
    "factory,env",
    [
        (Panther.make_panther_handler, {}),
        (Panther.make_panther_handler, {"PANTHER_API_HOST": "https://x"}),
        (SqlHandler.make_sql_handler, {}),
        (NoSqlHandler.make_nosql_handler, {}),
        (NoSqlHandler.make_nosql_handler, {"NOSQL_LOG_URI": "mongodb://localhost"}),
        (BlobHandler.make_blob_handler, {}),
        (BlobHandler.make_blob_handler, {"BLOB_LOG_CONTAINER": "logs"}),
        (_CountingFileHandler.make_file_handler, {}),
        (AdxHandler.make_adx_handler, {}),
        (AdxHandler.make_adx_handler, {"ADX_CLUSTER_URI": "https://c"}),
        (EventHubsHandler.make_event_hubs_handler, {}),
        (EventHubsHandler.make_event_hubs_handler, {"EVENTHUB_FQNS": "ns.servicebus.windows.net"}),
        (Panther.make_panther_search_client, {}),
        (Panther.make_panther_search_client, {"PANTHER_API_HOST": "https://x"}),
    ],
)
def test_factory_returns_none_when_incomplete(monkeypatch, factory, env) -> None:
    for key in (
        "PANTHER_API_HOST",
        "PANTHER_LOG_SOURCE_ID",
        "PANTHER_LOG_SOURCE_TOKEN",
        "PANTHER_API_KEY",
        "SQL_LOG_DSN",
        "NOSQL_LOG_URI",
        "NOSQL_LOG_DATABASE",
        "BLOB_LOG_CONTAINER",
        "BLOB_LOG_ACCOUNT_URL",
        "BLOB_LOG_CONNECTION_STRING",
        "FILE_LOG_PATH",
        "ADX_CLUSTER_URI",
        "ADX_DATABASE",
        "EVENTHUB_FQNS",
        "EVENTHUB_NAME",
    ):
        monkeypatch.delenv(key, raising=False)
    for key, value in env.items():
        monkeypatch.setenv(key, value)
    assert factory() is None


def test_panther_factory_returns_none_without_requests(monkeypatch) -> None:
    monkeypatch.setenv("PANTHER_API_HOST", "https://x")
    monkeypatch.setenv("PANTHER_LOG_SOURCE_ID", "1")
    monkeypatch.setenv("PANTHER_LOG_SOURCE_TOKEN", "tok")

    def _boom() -> object:
        raise ImportError("no requests")

    monkeypatch.setattr(
        "vibey.infrastructure.bootstrap.services.panther.Panther._build_session", _boom
    )
    assert Panther.make_panther_handler() is None


def test_sql_factory_returns_none_without_sqlalchemy(monkeypatch) -> None:
    monkeypatch.setenv("SQL_LOG_DSN", "sqlite:///:memory:")

    def _boom(*a, **k) -> object:
        raise ImportError("no sqlalchemy")

    monkeypatch.setattr(
        "vibey.infrastructure.bootstrap.controllers.sql_handler.SqlHandler._build_engine", _boom
    )
    assert SqlHandler.make_sql_handler() is None


def test_blob_factory_returns_none_without_sdk(monkeypatch) -> None:
    monkeypatch.setenv("BLOB_LOG_CONTAINER", "logs")
    monkeypatch.setenv("BLOB_LOG_CONNECTION_STRING", "UseDevelopmentStorage=true")

    def _boom(**k) -> object:
        raise ImportError("no azure.storage.blob")

    monkeypatch.setattr(
        "vibey.infrastructure.bootstrap.controllers.blob_handler.BlobHandler._build_container_client",
        _boom,
    )
    assert BlobHandler.make_blob_handler() is None
