# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Recording and replay at the `PostgresOrm` seam (#438)."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any
from uuid import uuid4

import pytest
from sqlalchemy import func, literal, select
from sqlalchemy.exc import DBAPIError, IntegrityError

from tests.fakes.db import MemoryResult
from tests.fakes.sql_replay import (
    RecordingOrm,
    ReplayOrm,
    SchemaDigest,
    SqlExchange,
    SqlTranscript,
)


def _locked(key: int) -> Any:
    return select(func.pg_try_advisory_lock(literal(key)))


def _transcript(*answers: tuple[int, object]) -> SqlTranscript:
    return SqlTranscript(
        "digest",
        [
            SqlExchange(*SqlTranscript.statement(_locked(key)), ["locked"], [[answer]], 1)
            for key, answer in answers
        ],
    )


async def test_replay_answers_in_order_however_the_connection_is_opened() -> None:
    orm = ReplayOrm(_transcript((1, True), (1, False), (2, True)))

    async with orm.autocommit() as conn:
        assert await conn.scalar(_locked(1)) is True
    async with orm.connect() as conn:
        assert (await conn.scalars(_locked(1))).one() is False
    async with orm.transaction() as conn:
        assert (await conn.execute(_locked(2))).all() == [(True,)]

    assert orm.unplayed == []


async def test_replay_rejects_an_unexpected_statement_with_a_diff() -> None:
    orm = ReplayOrm(_transcript((1, True)))

    async with orm.connect() as conn:
        with pytest.raises(AssertionError, match=r"(?s)-\{'param_1': 1\}.*\+\{'param_1': 9\}"):
            await conn.scalar(_locked(9))
        assert len(orm.unplayed) == 1
        await conn.scalar(_locked(1))
        with pytest.raises(AssertionError, match="the transcript has ended"):
            await conn.scalar(_locked(1))


@pytest.mark.parametrize(("sqlstate", "kind"), [("23505", IntegrityError), ("42P01", DBAPIError)])
async def test_replay_raises_a_recorded_error(sqlstate: str, kind: type[Exception]) -> None:
    sql, params = SqlTranscript.statement(_locked(1))
    orm = ReplayOrm(SqlTranscript("digest", [SqlExchange(sql, params, sqlstate=sqlstate)]))

    async with orm.connect() as conn:
        with pytest.raises(kind) as raised:
            await conn.execute(_locked(1))

    assert type(raised.value) is kind
    assert getattr(raised.value.orig, "sqlstate", None) == sqlstate  # type: ignore[attr-defined]


async def test_replay_has_no_engine_or_session() -> None:
    orm = ReplayOrm(_transcript((1, True)))

    with pytest.raises(NotImplementedError, match="no engine"):
        _ = orm.engine
    with pytest.raises(NotImplementedError, match="sessions"):
        orm.session()
    await orm.dispose()
    assert orm.unplayed == []


class _Result:
    returns_rows = True
    rowcount = 1

    def keys(self) -> list[str]:
        return ["locked"]

    def all(self) -> list[tuple[object]]:
        return [(True,)]


class _Connection:
    """A driver connection that answers once, then refuses."""

    def __init__(self) -> None:
        self.calls = 0

    async def execute(self, statement: object, parameters: object = None) -> _Result:
        self.calls += 1
        if self.calls > 3:
            original = Exception("no")
            original.sqlstate = "42501"  # type: ignore[attr-defined]
            raise DBAPIError("SELECT", {}, original)
        return _Result()


class _Orm:
    def __init__(self) -> None:
        self.connection = _Connection()
        self.engine = "engine"
        self.disposed = False

    @asynccontextmanager
    async def connect(self) -> AsyncIterator[_Connection]:
        yield self.connection

    transaction = autocommit = connect

    async def dispose(self) -> None:
        self.disposed = True


async def test_recording_writes_what_was_asked_and_answered() -> None:
    real = _Orm()
    transcript = SqlTranscript("digest")
    orm = RecordingOrm(real, transcript)

    async with orm.connect() as conn:
        assert await conn.scalar(_locked(1)) is True
    async with orm.transaction() as conn:
        assert (await conn.scalars(_locked(2))).all() == [True]
    async with orm.autocommit() as conn:
        assert isinstance(await conn.execute(_locked(3)), MemoryResult)
        with pytest.raises(DBAPIError):
            await conn.execute(_locked(4))

    assert [each.params["param_1"] for each in transcript.exchanges] == [1, 2, 3, 4]
    assert transcript.exchanges[-1].sqlstate == "42501"
    assert orm.engine == "engine"
    with pytest.raises(NotImplementedError, match="sessions"):
        orm.session()
    await orm.dispose()
    assert real.disposed


def test_a_transcript_round_trips_through_json(tmp_path: Path) -> None:
    values = [uuid4(), datetime.now(UTC), Decimal("1.50"), b"\x00\xff", None, {"a": [1]}]
    written = SqlTranscript("digest", [SqlExchange("SELECT 1", {}, ["a"], [values], 1)])

    written.dump(tmp_path / "t.json")

    assert SqlTranscript.load(tmp_path / "t.json") == written
    with pytest.raises(TypeError, match="cannot hold object"):
        SqlTranscript("digest", [SqlExchange("SELECT 1", {"a": object()})]).dump(
            tmp_path / "u.json"
        )


def test_the_schema_digest_changes_with_a_migration(tmp_path: Path) -> None:
    migration = tmp_path / "0001_a.sql"
    migration.write_text("CREATE TABLE a ();")
    before = SchemaDigest.of(tmp_path)

    migration.write_text("CREATE TABLE a (); -- a comment")

    assert SchemaDigest.of(tmp_path) != before
    assert len(SchemaDigest.current()) == 64
