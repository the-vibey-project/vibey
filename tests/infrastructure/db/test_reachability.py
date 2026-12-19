"""The database probe `vibey up` uses: connect, say why not, never leak the DSN."""

from typing import Any

import pytest

from vibey.infrastructure.db.reachability import PostgresReachability


class Conn:
    closed = False

    async def close(self) -> None:
        self.closed = True


def test_a_reachable_database_returns_none_and_closes(monkeypatch: pytest.MonkeyPatch) -> None:
    conn = Conn()

    async def connect(dsn: str, **kwargs: Any) -> Conn:
        assert dsn == "postgresql://secret:pw@h/db" and kwargs["timeout"] == 2.0
        return conn

    monkeypatch.setattr("vibey.infrastructure.db.reachability.asyncpg.connect", connect)

    assert PostgresReachability().check("postgresql://secret:pw@h/db", timeout=2.0) is None
    assert conn.closed


def test_an_unreachable_database_returns_a_reason_without_the_dsn(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def connect(dsn: str, **kwargs: Any) -> Conn:
        raise ConnectionRefusedError(f"cannot reach {dsn}")

    monkeypatch.setattr("vibey.infrastructure.db.reachability.asyncpg.connect", connect)

    reason = PostgresReachability().check("postgresql://secret:pw@h/db", timeout=2.0)

    assert reason is not None and "ConnectionRefusedError" in reason
    assert "secret" not in reason and "pw@" not in reason


def test_a_timeout_is_a_reason(monkeypatch: pytest.MonkeyPatch) -> None:
    async def connect(dsn: str, **kwargs: Any) -> Conn:
        raise TimeoutError

    monkeypatch.setattr("vibey.infrastructure.db.reachability.asyncpg.connect", connect)

    assert "TimeoutError" in (PostgresReachability().check("postgresql://h/db", timeout=1.0) or "")
