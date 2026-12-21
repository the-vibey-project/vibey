# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The in-memory probe server answers what it claims to, and refuses the rest."""

import pytest

from tests.fakes.postgres_probe import InMemoryPostgresServer
from vibey.infrastructure.engine.repositories.asyncpg_connector import AsyncpgConnector
from vibey.infrastructure.engine.services.interfaces.postgres_connector_interface import (
    PostgresConnectorInterface,
)


async def test_probe_answers_version_and_migrations() -> None:
    server = InMemoryPostgresServer(server_version_num=160004, applied={"0002_b", "0001_a"})
    conn = await server.connector().connect("postgresql://u@h/db")
    assert await conn.fetchval("SHOW server_version_num") == "160004"
    assert await conn.fetch("SELECT version FROM schema_migration") == [
        {"version": "0001_a"},
        {"version": "0002_b"},
    ]
    assert server.dsns == ["postgresql://u@h/db"]
    await conn.close()
    assert conn.closed is True


async def test_probe_refuses_unknown_sql() -> None:
    conn = await InMemoryPostgresServer().connector().connect("postgresql://u@h/db")
    with pytest.raises(AssertionError, match="probe server does not answer: SELECT 1"):
        await conn.fetchval("SELECT 1")
    with pytest.raises(AssertionError, match="probe server does not answer: SELECT 2"):
        await conn.fetch("SELECT 2")


async def test_probe_raises_the_errors_it_was_given() -> None:
    server = InMemoryPostgresServer(
        version_error=RuntimeError("no version"), migrations_error=RuntimeError("no table")
    )
    conn = await server.connector().connect("postgresql://u@h/db")
    with pytest.raises(RuntimeError, match="no version"):
        await conn.fetchval("SHOW server_version_num")
    with pytest.raises(RuntimeError, match="no table"):
        await conn.fetch("SELECT version FROM schema_migration")


async def test_unreachable_probe_raises_oserror() -> None:
    server = InMemoryPostgresServer(reachable=False)
    with pytest.raises(OSError, match="connection refused"):
        await server.connector().connect("postgresql://u@h/db")
    assert server.connections == []


def test_asyncpg_connector_satisfies_the_seam() -> None:
    assert isinstance(AsyncpgConnector.asyncpg_connector(), PostgresConnectorInterface)
    assert isinstance(InMemoryPostgresServer().connector(), PostgresConnectorInterface)
