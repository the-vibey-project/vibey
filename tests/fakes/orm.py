# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The `PostgresOrm` seam, in memory: results are scripted and statements recorded."""

from collections.abc import AsyncIterator, Iterable, Mapping, Sequence
from contextlib import asynccontextmanager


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


class FakeRawConnection:
    """What `get_raw_connection` hands over: a driver connection nothing is scripted on."""

    def __init__(self) -> None:
        self.driver_connection = object()


class FakeConnection:
    """Answers from the script, then with empty results once it runs out."""

    def __init__(self, results: Iterable[FakeResult]) -> None:
        self._results = list(results)
        self.statements: list[object] = []
        self.endings: list[str] = []

    async def execute(self, statement: object, parameters: object = None) -> FakeResult:
        self.statements.append(statement)
        return self._results.pop(0) if self._results else FakeResult()

    async def scalar(self, statement: object, parameters: object = None) -> object:
        return (await self.execute(statement, parameters)).scalar()

    async def get_raw_connection(self) -> "FakeRawConnection":
        return FakeRawConnection()

    def in_transaction(self) -> bool:
        return False

    async def commit(self) -> None:
        self.endings.append("commit")

    async def rollback(self) -> None:
        self.endings.append("rollback")


class FakeOrm:
    """Substitutes at the declared seam: one connection, whichever way it is opened."""

    def __init__(self, *results: FakeResult) -> None:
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
