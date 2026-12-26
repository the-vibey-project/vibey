# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""An in-memory engine factory that answers exactly what the database check asks.

The check's database surface is tiny: connect, read `server_version_num`, read the applied
migration versions, roll back, hand the driver connection to the security checks, close and
dispose. The server holds a version and a set of applied migrations and answers those
honestly; any other statement is refused, so a check that starts asking something new fails
loudly here instead of passing against a fake that says yes to everything. It implements
`AsyncEngineFactoryInterface`, the family's engine seam.
"""

from collections.abc import Iterable
from typing import Any

VERSION_QUESTION = "current_setting"
MIGRATIONS_QUESTION = "FROM schema_migration"


class _Rows:
    def __init__(self, values: list[str]) -> None:
        self._values = values

    def scalars(self) -> "_Rows":
        return self

    def all(self) -> list[str]:
        return list(self._values)


class _Raw:
    def __init__(self, driver_connection: object) -> None:
        self.driver_connection = driver_connection


class InMemoryDatabaseConnection:
    def __init__(self, server: "InMemoryDatabaseEngines") -> None:
        self._server = server
        self.closed = False
        self.rollbacks = 0
        self.driver = object()

    async def scalar(self, statement: object) -> str:
        if VERSION_QUESTION not in str(statement):
            raise AssertionError(f"probe server does not answer: {statement}")
        if self._server.version_error is not None:
            raise self._server.version_error
        return self._server.server_version_num

    async def execute(self, statement: object) -> _Rows:
        if MIGRATIONS_QUESTION not in str(statement):
            raise AssertionError(f"probe server does not answer: {statement}")
        if self._server.migrations_error is not None:
            raise self._server.migrations_error
        return _Rows(sorted(self._server.applied))

    async def rollback(self) -> None:
        self.rollbacks += 1

    async def get_raw_connection(self) -> _Raw:
        return _Raw(self.driver)

    async def close(self) -> None:
        self.closed = True


class InMemoryDatabaseEngine:
    def __init__(self, server: "InMemoryDatabaseEngines") -> None:
        self._server = server
        self.disposed = False

    async def connect(self) -> InMemoryDatabaseConnection:
        if not self._server.reachable:
            raise OSError("connection refused")
        connection = InMemoryDatabaseConnection(self._server)
        self._server.connections.append(connection)
        return connection

    async def dispose(self) -> None:
        self.disposed = True


class InMemoryDatabaseEngines:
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
        self.asked: list[tuple[str, dict[str, Any]]] = []
        self.engines: list[InMemoryDatabaseEngine] = []
        self.connections: list[InMemoryDatabaseConnection] = []

    def url(self, dsn: str) -> str:
        return dsn

    def create(self, dsn: str, **options: Any) -> InMemoryDatabaseEngine:
        self.asked.append((dsn, options))
        engine = InMemoryDatabaseEngine(self)
        self.engines.append(engine)
        return engine

    def from_env(self, *, dsn_env: str = "VIBEY_PG_URL", **options: Any) -> InMemoryDatabaseEngine:
        return self.create(dsn_env, **options)
