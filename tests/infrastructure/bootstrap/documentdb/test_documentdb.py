# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""DocumentDB tests."""

from __future__ import annotations

import pytest

from tests.fakes.bootstrap_transports import InMemoryDocumentStore
from vibey.infrastructure.bootstrap.services.documentdb import Documentdb


def test_documentdb_health_error_without_uri(monkeypatch) -> None:
    monkeypatch.delenv("NOSQL_URI", raising=False)
    result = Documentdb.documentdb_health()
    assert result["status"] == "error"


def test_documentdb_health_ok(monkeypatch) -> None:
    pytest.importorskip("pymongo")
    monkeypatch.setenv("NOSQL_URI", "mongodb://localhost:27017")
    monkeypatch.setenv("NOSQL_DATABASE", "admin")
    store = InMemoryDocumentStore()
    result = Documentdb.documentdb_health(client_factory=store)
    assert result["status"] == "ok"
    assert store.commands == ["ping"]
    assert store.closed == 1
