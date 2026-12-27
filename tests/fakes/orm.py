# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The `PostgresOrm` seam, in memory: results are scripted and statements recorded."""

from collections.abc import AsyncIterator, Generator, Iterable, Iterator, Mapping, Sequence
from contextlib import asynccontextmanager
from typing import Any


class FakeResult:
    """One scripted answer, read the way a SQLAlchemy result is read."""

    def __init__(
        self,
        rows: Sequence[Mapping[str, object]] = (),
        *,
        rowcount: int | None = None,
        scalar: object = None,
    ) -> None:
        self._rows = list(rows)
        self._scalar = scalar
        self.rowcount = len(self._rows) if rowcount is None else rowcount

    def mappings(self) -> "FakeResult":
        return self

    def first(self) -> Mapping[str, object] | None:
        return self._rows[0] if self._rows else None

    def one(self) -> Mapping[str, object]:
        assert len(self._rows) == 1, f"expected exactly one row, scripted {len(self._rows)}"
        return self._rows[0]

    def all(self) -> list[Mapping[str, object]]:
        return list(self._rows)

    def scalar(self) -> object:
        return self._scalar

    def scalar_one(self) -> object:
        assert self._scalar is not None, "expected one value, scripted none"
        return self._scalar

    def scalars(self) -> "FakeResult":
        return self

    def __iter__(self) -> Iterator[Mapping[str, object]]:
        return iter(self._rows)


class FakeDriver:
    """The driver connection under a fake one: it keeps what it was told to do."""

    def __init__(self) -> None:
        self.scripts: list[str] = []
        self.listeners: dict[str, object] = {}

    async def execute(self, script: str) -> None:
        self.scripts.append(script)

    async def add_listener(self, channel: str, callback: object) -> None:
        self.listeners[channel] = callback

    async def remove_listener(self, channel: str, callback: object) -> None:
        del self.listeners[channel]


class FakeRawConnection:
    """What `get_raw_connection` hands over."""

    def __init__(self, driver: FakeDriver) -> None:
        self.driver_connection = driver


class FakeConnection:
    """Answers from the script, then with empty results once it runs out. A scripted
    exception is raised in its statement's place."""

    def __init__(self, results: Iterable[FakeResult | BaseException]) -> None:
        self._results = list(results)
        self.driver = FakeDriver()
        self.statements: list[object] = []
        self.parameters: list[object] = []
        self.options: dict[str, object] = {}
        self.closed = False
        self.transacting = False
        self.endings: list[str] = []

    async def execute(self, statement: object, parameters: object = None) -> FakeResult:
        self.statements.append(statement)
        self.parameters.append(parameters)
        answer = self._results.pop(0) if self._results else FakeResult()
        if isinstance(answer, BaseException):
            raise answer
        return answer

    async def scalars(self, statement: object, parameters: object = None) -> FakeResult:
        return await self.execute(statement, parameters)

    async def execution_options(self, **options: object) -> "FakeConnection":
        self.options.update(options)
        return self

    @asynccontextmanager
    async def begin(self) -> AsyncIterator[None]:
        yield

    async def close(self) -> None:
        self.closed = True

    async def scalar(self, statement: object, parameters: object = None) -> object:
        return (await self.execute(statement, parameters)).scalar()

    async def get_raw_connection(self) -> "FakeRawConnection":
        return FakeRawConnection(self.driver)

    def in_transaction(self) -> bool:
        return self.transacting

    async def commit(self) -> None:
        self.endings.append("commit")

    async def rollback(self) -> None:
        self.endings.append("rollback")


class FakeOrm:
    """Substitutes at the declared seam: one connection, whichever way it is opened."""

    def __init__(self, *results: FakeResult | BaseException) -> None:
        self.connection = FakeConnection(results)
        self.disposed = False
        self._engine = object()

    @property
    def engine(self) -> object:
        # Never raises: `isinstance` against the runtime-checkable Protocol reads it.
        return self._engine

    @asynccontextmanager
    async def connect(self) -> AsyncIterator[FakeConnection]:
        yield self.connection

    @asynccontextmanager
    async def transaction(self) -> AsyncIterator[FakeConnection]:
        yield self.connection

    @asynccontextmanager
    async def autocommit(self) -> AsyncIterator[FakeConnection]:
        yield self.connection

    @asynccontextmanager
    async def session(self) -> AsyncIterator[FakeConnection]:
        raise NotImplementedError("FakeOrm scripts connections, not ORM sessions")
        yield self.connection  # unreachable: makes this an async generator

    async def dispose(self) -> None:
        self.disposed = True


class FakeEngine:
    """An async engine whose one connection is a `FakeConnection`."""

    def __init__(self, connection: FakeConnection, options: Mapping[str, object]) -> None:
        self.connection = connection
        self.options = dict(options)
        self.disposed = False

    def connect(self) -> "FakeOpening":
        return FakeOpening(self.connection)

    begin = connect

    async def dispose(self) -> None:
        self.disposed = True


class FakeOpening:
    """What `AsyncEngine.connect()` returns: awaited, or entered."""

    def __init__(self, connection: FakeConnection) -> None:
        self._connection = connection

    async def _opened(self) -> FakeConnection:
        return self._connection

    def __await__(self) -> Generator[Any, None, FakeConnection]:
        return self._opened().__await__()

    async def __aenter__(self) -> FakeConnection:
        return self._connection

    async def __aexit__(self, *_: object) -> None:
        self._connection.closed = True


class FakeEngines:
    """`AsyncEngineFactoryInterface`, over one scripted connection."""

    def __init__(self, *results: FakeResult | BaseException) -> None:
        self.connection = FakeConnection(results)
        self.engines: list[FakeEngine] = []

    def url(self, dsn: str) -> str:
        return dsn

    def create(self, dsn: str, **options: object) -> FakeEngine:
        engine = FakeEngine(self.connection, options)
        self.engines.append(engine)
        return engine

    def from_env(self, *, dsn_env: str = "VIBEY_PG_URL", **options: object) -> FakeEngine:
        return self.create(dsn_env, **options)
