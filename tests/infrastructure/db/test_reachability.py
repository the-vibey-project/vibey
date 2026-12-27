# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The database probe `vibey up` uses: connect, say why not, never leak the DSN."""

from typing import Any

import pytest
from sqlalchemy.pool import NullPool

from tests.fakes.database_engines import InMemoryDatabaseEngine, InMemoryDatabaseEngines
from vibey.infrastructure.engine.repositories.postgres_reachability import PostgresReachability


class Refusing(InMemoryDatabaseEngines):
    """The family's engines, whose one connection fails as `error` says."""

    def __init__(self, error: Exception) -> None:
        super().__init__()
        self.error = error

    def create(self, dsn: str, **options: Any) -> InMemoryDatabaseEngine:
        engine = super().create(dsn, **options)

        async def connect() -> Any:
            raise self.error

        engine.connect = connect  # type: ignore[method-assign]
        return engine


def test_a_reachable_database_returns_none_and_releases_everything() -> None:
    engines = InMemoryDatabaseEngines()

    reason = PostgresReachability(engines).check("postgresql://secret:pw@h/db", timeout=2.0)

    assert reason is None
    assert engines.asked == [
        ("postgresql://secret:pw@h/db", {"poolclass": NullPool, "connect_args": {"timeout": 2.0}})
    ]
    assert [c.closed for c in engines.connections] == [True]
    assert [e.disposed for e in engines.engines] == [True]


def test_an_unreachable_database_returns_a_reason_without_the_dsn() -> None:
    dsn = "postgresql://secret:pw@h/db"
    engines = Refusing(ConnectionRefusedError(f"cannot reach {dsn}"))

    reason = PostgresReachability(engines).check(dsn, timeout=2.0)

    assert reason is not None and "ConnectionRefusedError" in reason
    assert "secret" not in reason and "pw@" not in reason
    assert [e.disposed for e in engines.engines] == [True]


def test_a_timeout_is_a_reason() -> None:
    probe = PostgresReachability(Refusing(TimeoutError()))

    assert "TimeoutError" in (probe.check("postgresql://h/db", timeout=1.0) or "")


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
def test_a_password_quoted_on_its_own_is_redacted_too(dsn: str, secrets: tuple[str, ...]) -> None:
    probe = PostgresReachability(Refusing(ConnectionError("bad: " + " ".join(secrets))))

    reason = probe.check(dsn, timeout=1.0) or ""

    for secret in secrets:
        assert secret not in reason
    assert reason.startswith("ConnectionError:")


def test_a_dsn_that_will_not_parse_still_yields_a_reason() -> None:
    probe = PostgresReachability(Refusing(ValueError("bad")))

    assert probe.check("postgresql://[::1", timeout=1.0) == "ValueError: bad"


def test_the_family_engine_answers_against_a_real_server(database_url: str) -> None:
    assert PostgresReachability().check(database_url, timeout=5.0) is None

    reason = PostgresReachability().check(f"{database_url}_absent", timeout=5.0) or ""

    assert reason.startswith("InvalidCatalogNameError:")
