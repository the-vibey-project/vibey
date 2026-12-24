# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`PostgresOrm.from_dsn` builds PostgreSQL engines only, through the family's factory."""

from typing import Any

import pytest
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from vibey.infrastructure.bootstrap.services.async_engine_factory import AsyncEngineFactory
from vibey.infrastructure.engine.models.unsupported_database_url import UnsupportedDatabaseUrl
from vibey.infrastructure.engine.repositories.interfaces.postgres_orm_interface import (
    PostgresOrmInterface,
)
from vibey.infrastructure.engine.repositories.postgres_orm import PostgresOrm


class RecordingEngines(AsyncEngineFactory):
    """The family's factory, remembering what it was asked to build. Nothing connects."""

    def __init__(self) -> None:
        self.options: dict[str, Any] = {}
        self.built: AsyncEngine = create_async_engine("postgresql+asyncpg://u@h/db")

    def create(self, dsn: str, **options: Any) -> AsyncEngine:
        self.options = options
        return self.built


@pytest.mark.parametrize("dsn", ["sqlite:///x", "mysql://u@h/db"])
def test_a_url_that_is_not_postgres_is_refused(dsn: str) -> None:
    with pytest.raises(UnsupportedDatabaseUrl) as refused:
        PostgresOrm.from_dsn(dsn)

    assert refused.value.scheme == dsn.split("://")[0]
    assert "ADR-0002" in str(refused.value)


def test_the_refusal_never_repeats_the_password() -> None:
    with pytest.raises(UnsupportedDatabaseUrl) as refused:
        PostgresOrm.from_dsn("mysql://u:secret@h/db")

    assert "secret" not in str(refused.value)


def test_a_dsn_with_no_scheme_is_not_repeated_at_all() -> None:
    with pytest.raises(UnsupportedDatabaseUrl) as refused:
        PostgresOrm.from_dsn("host=h password=secret")

    assert refused.value.scheme == ""
    assert "secret" not in str(refused.value)


async def test_from_dsn_builds_through_the_injected_factory() -> None:
    engines = RecordingEngines()

    orm = PostgresOrm.from_dsn("postgres://u@h/db", engines=engines)

    assert orm.engine is engines.built
    assert engines.options == {"echo": False, "pool_size": 10, "max_overflow": 0}
    PostgresOrm.from_dsn(
        "postgresql://u@h/db", echo=True, pool_size=2, max_overflow=1, engines=engines
    )
    assert engines.options == {"echo": True, "pool_size": 2, "max_overflow": 1}
    await orm.dispose()


async def test_the_seam_is_declared() -> None:
    orm = PostgresOrm.from_dsn("postgresql://u@h/db")

    assert isinstance(orm, PostgresOrmInterface)
    await orm.dispose()
