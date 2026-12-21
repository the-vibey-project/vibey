# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""DocumentDB tests."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

from vibey.infrastructure.bootstrap.services.documentdb import Documentdb


def test_documentdb_health_error_without_uri(monkeypatch) -> None:
    monkeypatch.delenv("NOSQL_URI", raising=False)
    result = Documentdb.documentdb_health()
    assert result["status"] == "error"


def test_documentdb_health_ok(monkeypatch) -> None:
    pytest.importorskip("pymongo")
    monkeypatch.setenv("NOSQL_URI", "mongodb://localhost:27017")
    monkeypatch.setenv("NOSQL_DATABASE", "admin")
    client = MagicMock()
    with patch(
        "vibey.infrastructure.bootstrap.services.documentdb.Documentdb.mongo_client_from_env",
        return_value=client,
    ):
        result = Documentdb.documentdb_health()
    assert result["status"] == "ok"
    client.close.assert_called_once()
