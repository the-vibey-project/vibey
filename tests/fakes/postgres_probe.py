# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""An in-memory PostgreSQL server that answers exactly what the cluster preflight asks.

The preflight's database surface is tiny: connect, `SHOW server_version_num`, one
`SELECT version FROM schema_migration`, and `close`. This server holds a version and a set of
applied migrations and answers those honestly; any other statement is refused, so a check
that starts asking something new fails loudly here instead of passing against a fake that
says yes to everything. It implements `PostgresConnectorInterface`.
"""

from collections.abc import Iterable
from typing import Any

VERSION_SQL = "SHOW server_version_num"
MIGRATIONS_SQL = "SELECT version FROM schema_migration"


class InMemoryPostgresConnection:
    def __init__(self, server: "InMemoryPostgresServer") -> None:
        self._server = server
        self.closed = False

    async def fetchval(self, sql: str, *args: Any) -> Any:
        if sql != VERSION_SQL:
            raise AssertionError(f"probe server does not answer: {sql}")
        if self._server.version_error is not None:
            raise self._server.version_error
        return self._server.server_version_num

    async def fetch(self, sql: str, *args: Any) -> list[dict[str, str]]:
        if sql != MIGRATIONS_SQL:
            raise AssertionError(f"probe server does not answer: {sql}")
        if self._server.migrations_error is not None:
            raise self._server.migrations_error
        return [{"version": version} for version in sorted(self._server.applied)]

    async def close(self) -> None:
        self.closed = True


class _Connector:
    def __init__(self, server: "InMemoryPostgresServer") -> None:
        self._server = server

    async def connect(self, dsn: str) -> InMemoryPostgresConnection:
        if not self._server.reachable:
            raise OSError("connection refused")
        self._server.dsns.append(dsn)
        connection = InMemoryPostgresConnection(self._server)
        self._server.connections.append(connection)
        return connection


class InMemoryPostgresServer:
    def __init__(
        self,
        *,
        server_version_num: str | int = "170002",
        applied: Iterable[str] = (),
        reachable: bool = True,
        version_error: Exception | None = None,
        migrations_error: Exception | None = None,
    ) -> None:
        self.server_version_num = str(server_version_num)
        self.applied = set(applied)
        self.reachable = reachable
        self.version_error = version_error
        self.migrations_error = migrations_error
        self.dsns: list[str] = []
        self.connections: list[InMemoryPostgresConnection] = []

    def connector(self) -> _Connector:
        return _Connector(self)
