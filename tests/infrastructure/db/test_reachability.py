# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The database probe `vibey up` uses: connect, say why not, never leak the DSN."""

from typing import Any

import pytest

from vibey.infrastructure.engine.repositories.postgres_reachability import PostgresReachability


class Conn:
    closed = False

    async def close(self) -> None:
        self.closed = True


def test_a_reachable_database_returns_none_and_closes(monkeypatch: pytest.MonkeyPatch) -> None:
    conn = Conn()

    async def connect(dsn: str, **kwargs: Any) -> Conn:
        assert dsn == "postgresql://secret:pw@h/db" and kwargs["timeout"] == 2.0
        return conn

    monkeypatch.setattr(
        "vibey.infrastructure.engine.repositories.postgres_reachability.asyncpg.connect", connect
    )

    assert PostgresReachability().check("postgresql://secret:pw@h/db", timeout=2.0) is None
    assert conn.closed


def test_an_unreachable_database_returns_a_reason_without_the_dsn(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def connect(dsn: str, **kwargs: Any) -> Conn:
        raise ConnectionRefusedError(f"cannot reach {dsn}")

    monkeypatch.setattr(
        "vibey.infrastructure.engine.repositories.postgres_reachability.asyncpg.connect", connect
    )

    reason = PostgresReachability().check("postgresql://secret:pw@h/db", timeout=2.0)

    assert reason is not None and "ConnectionRefusedError" in reason
    assert "secret" not in reason and "pw@" not in reason


def test_a_timeout_is_a_reason(monkeypatch: pytest.MonkeyPatch) -> None:
    async def connect(dsn: str, **kwargs: Any) -> Conn:
        raise TimeoutError

    monkeypatch.setattr(
        "vibey.infrastructure.engine.repositories.postgres_reachability.asyncpg.connect", connect
    )

    assert "TimeoutError" in (PostgresReachability().check("postgresql://h/db", timeout=1.0) or "")


@pytest.mark.parametrize(
    ("dsn", "secrets"),
    [
        ("postgresql://u:p%40ss%2Fw@h/db", ("p@ss/w", "p%40ss%2Fw")),
        (
            "postgresql://u:hunter2@h/db?password=qq&sslpassword=zz",
            ("hunter2", "qq", "zz"),
        ),
        ("postgresql://u@h/db?password=qq", ("qq",)),
    ],
)
def test_a_password_quoted_on_its_own_is_redacted_too(
    monkeypatch: pytest.MonkeyPatch, dsn: str, secrets: tuple[str, ...]
) -> None:
    async def connect(url: str, **kwargs: Any) -> Conn:
        raise ConnectionError("bad: " + " ".join(secrets))

    monkeypatch.setattr(
        "vibey.infrastructure.engine.repositories.postgres_reachability.asyncpg.connect", connect
    )

    reason = PostgresReachability().check(dsn, timeout=1.0) or ""

    for secret in secrets:
        assert secret not in reason
    assert reason.startswith("ConnectionError:")


def test_a_dsn_that_will_not_parse_still_yields_a_reason(monkeypatch: pytest.MonkeyPatch) -> None:
    async def connect(url: str, **kwargs: Any) -> Conn:
        raise ValueError("bad")

    monkeypatch.setattr(
        "vibey.infrastructure.engine.repositories.postgres_reachability.asyncpg.connect", connect
    )

    assert PostgresReachability().check("postgresql://[::1", timeout=1.0) == "ValueError: bad"
