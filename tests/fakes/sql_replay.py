# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""PostgreSQL's own answers, recorded at the `PostgresOrm` seam and replayed (#438).

For the statements `InMemoryOrm` refuses because only PostgreSQL can evaluate them
(advisory locks, for one), a transcript records each compiled statement, its parameters
and the answer. Replay is strict: the next statement must be the next one recorded. The
transcript also carries a digest of the migrations, so it goes stale the moment the
schema moves; `tests/meta/test_sql_transcripts.py` fails then.
"""

import difflib
import hashlib
import json
from collections.abc import AsyncIterator, Callable, Mapping, Sequence
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any
from uuid import UUID

from sqlalchemy.dialects import postgresql
from sqlalchemy.exc import DBAPIError, IntegrityError

from tests.fakes.db import MemoryResult
from vibey.infrastructure.engine.repositories.migration_catalog import MigrationCatalog

#: How a value JSON has no type for is written, and read back.
_DECODERS: Mapping[str, Callable[[str], object]] = {
    "$uuid": UUID,
    "$datetime": datetime.fromisoformat,
    "$decimal": Decimal,
    "$bytes": bytes.fromhex,
    "$timedelta": lambda seconds: timedelta(seconds=float(seconds)),
}


class SchemaDigest:
    """One hash over the names and contents of the migrations."""

    @staticmethod
    def of(directory: Path) -> str:
        digest = hashlib.sha256()
        for path in sorted(directory.glob("*.sql")):
            digest.update(path.name.encode() + b"\0" + path.read_bytes() + b"\0")
        return digest.hexdigest()

    @staticmethod
    def current() -> str:
        return SchemaDigest.of(MigrationCatalog.packaged().directory)


@dataclass(frozen=True)
class SqlExchange:
    """One statement and what PostgreSQL said: rows, or the SQLSTATE it refused with."""

    sql: str
    params: Mapping[str, object]
    keys: Sequence[str] = ()
    rows: Sequence[Sequence[object]] = ()
    rowcount: int = 0
    sqlstate: str | None = None


@dataclass
class SqlTranscript:
    schema_digest: str
    exchanges: list[SqlExchange] = field(default_factory=list)

    @staticmethod
    def statement(statement: Any) -> tuple[str, dict[str, object]]:
        """The statement as PostgreSQL would be sent it, on one line, with its parameters."""
        compiled = statement.compile(dialect=postgresql.dialect())
        return " ".join(str(compiled).split()), dict(compiled.params)

    @classmethod
    def issued(cls, statement: Any, parameters: object = None) -> tuple[str, dict[str, object]]:
        """`statement`, with any execution-time parameters, spelt as a transcript holds
        them: a round trip through the file's encoding, so a tuple and a list compare
        equal, and so do an enum and its value."""
        sql, params = cls.statement(statement)
        if parameters is not None:
            params["$parameters"] = parameters
        return sql, json.loads(json.dumps(params, default=cls._encode), object_hook=cls._decode)

    @classmethod
    def load(cls, path: Path) -> "SqlTranscript":
        data = json.loads(path.read_text(encoding="utf-8"), object_hook=cls._decode)
        return cls(data["schema_digest"], [SqlExchange(**each) for each in data["exchanges"]])

    def dump(self, path: Path) -> None:
        data = {
            "schema_digest": self.schema_digest,
            "exchanges": [vars(exchange) for exchange in self.exchanges],
        }
        path.write_text(json.dumps(data, indent=2, default=self._encode) + "\n", "utf-8")

    @staticmethod
    def _encode(value: object) -> dict[str, str]:
        if isinstance(value, UUID):
            return {"$uuid": str(value)}
        if isinstance(value, datetime):
            return {"$datetime": value.isoformat()}
        if isinstance(value, Decimal):
            return {"$decimal": str(value)}
        if isinstance(value, bytes):
            return {"$bytes": value.hex()}
        if isinstance(value, timedelta):
            return {"$timedelta": str(value.total_seconds())}
        raise TypeError(f"a transcript cannot hold {type(value).__name__}: {value!r}")

    @staticmethod
    def _decode(value: dict[str, Any]) -> object:
        for tag, decode in _DECODERS.items():
            if value.keys() == {tag}:
                return decode(value[tag])
        return value


class RecordingConnection:
    """Forwards to a real connection and writes down each answer."""

    def __init__(self, connection: Any, transcript: SqlTranscript) -> None:
        self._connection = connection
        self._transcript = transcript

    async def execute(self, statement: Any, parameters: Any = None) -> MemoryResult:
        sql, params = SqlTranscript.issued(statement, parameters)
        try:
            result = await self._connection.execute(statement, parameters)
        except DBAPIError as error:
            code = str(getattr(error.orig, "sqlstate", ""))
            self._transcript.exchanges.append(SqlExchange(sql, params, sqlstate=code))
            raise
        keys = list(result.keys()) if result.returns_rows else []
        rows = [list(row) for row in result.all()] if result.returns_rows else []
        self._transcript.exchanges.append(SqlExchange(sql, params, keys, rows, result.rowcount))
        return MemoryResult(keys, [tuple(row) for row in rows], result.rowcount)

    async def scalar(self, statement: Any, parameters: Any = None) -> Any:
        return (await self.execute(statement, parameters)).scalar()

    async def scalars(self, statement: Any, parameters: Any = None) -> Any:
        return (await self.execute(statement, parameters)).scalars()


class RecordingOrm:
    """A real `PostgresOrm` whose statements are written into a transcript."""

    def __init__(self, orm: Any, transcript: SqlTranscript) -> None:
        self._orm = orm
        self._transcript = transcript

    @property
    def engine(self) -> Any:
        return self._orm.engine

    @asynccontextmanager
    async def connect(self) -> AsyncIterator[RecordingConnection]:
        async with self._orm.connect() as connection:
            yield RecordingConnection(connection, self._transcript)

    @asynccontextmanager
    async def transaction(self) -> AsyncIterator[RecordingConnection]:
        async with self._orm.transaction() as connection:
            yield RecordingConnection(connection, self._transcript)

    @asynccontextmanager
    async def autocommit(self) -> AsyncIterator[RecordingConnection]:
        async with self._orm.autocommit() as connection:
            yield RecordingConnection(connection, self._transcript)

    def session(self) -> Any:
        raise NotImplementedError("RecordingOrm does not record ORM sessions")

    async def dispose(self) -> None:
        await self._orm.dispose()


class ReplayConnection:
    """Answers each statement from the transcript, in the order it was recorded."""

    def __init__(self, orm: "ReplayOrm") -> None:
        self._orm = orm

    async def execute(self, statement: Any, parameters: Any = None) -> MemoryResult:
        return self._orm.answer(statement, parameters)

    async def scalar(self, statement: Any, parameters: Any = None) -> Any:
        return self._orm.answer(statement, parameters).scalar()

    async def scalars(self, statement: Any, parameters: Any = None) -> Any:
        return self._orm.answer(statement, parameters).scalars()


class ReplayOrm:
    """The `PostgresOrm` seam, answered from a transcript."""

    def __init__(self, transcript: SqlTranscript) -> None:
        self._exchanges = list(transcript.exchanges)
        self._position = 0

    @property
    def engine(self) -> Any:
        raise NotImplementedError("ReplayOrm has no engine: nothing is connected")

    @property
    def unplayed(self) -> Sequence[SqlExchange]:
        return self._exchanges[self._position :]

    @asynccontextmanager
    async def connect(self) -> AsyncIterator[ReplayConnection]:
        yield ReplayConnection(self)

    @asynccontextmanager
    async def transaction(self) -> AsyncIterator[ReplayConnection]:
        yield ReplayConnection(self)

    @asynccontextmanager
    async def autocommit(self) -> AsyncIterator[ReplayConnection]:
        yield ReplayConnection(self)

    def session(self) -> Any:
        raise NotImplementedError("ReplayOrm does not replay ORM sessions")

    async def dispose(self) -> None:
        self._position = len(self._exchanges)

    def answer(self, statement: Any, parameters: object = None) -> MemoryResult:
        sql, params = SqlTranscript.issued(statement, parameters)
        if not self.unplayed:
            raise AssertionError(f"the transcript has ended, but this was issued: {sql}")
        expected = self.unplayed[0]
        if (expected.sql, dict(expected.params)) != (sql, params):
            diff = difflib.unified_diff(
                [expected.sql, repr(dict(expected.params))],
                [sql, repr(params)],
                "recorded",
                "issued",
                lineterm="",
            )
            raise AssertionError("\n".join(diff))
        self._position += 1
        if expected.sqlstate is not None:
            kind = IntegrityError if expected.sqlstate.startswith("23") else DBAPIError
            original = Exception(f"recorded SQLSTATE {expected.sqlstate}")
            original.sqlstate = expected.sqlstate  # type: ignore[attr-defined]
            raise kind(sql, params, original)
        rows = [tuple(row) for row in expected.rows]
        return MemoryResult(expected.keys, rows, expected.rowcount)
