# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""DB module tests."""

from __future__ import annotations

import pytest

pytest.importorskip("sqlalchemy")

from vibey.infrastructure.bootstrap.repositories.db import Db


def test_postgres_rls_statements() -> None:
    stmts = Db.postgres_rls_statements("orders")
    assert any("ROW LEVEL SECURITY" in s for s in stmts)


def test_db_health_ok(monkeypatch) -> None:
    monkeypatch.setenv("DATABASE_URL", "sqlite:///:memory:")
    result = Db.db_health()
    assert result["status"] == "ok"


def test_create_engine_from_env(monkeypatch) -> None:
    monkeypatch.setenv("DATABASE_URL", "sqlite:///:memory:")
    engine = Db.create_engine_from_env()
    assert engine is not None
    engine.dispose()
