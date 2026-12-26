# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The async, SQLAlchemy Core outbox (#352)."""

import asyncio
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

import pytest
from sqlalchemy import CheckConstraint, MetaData
from sqlalchemy.dialects.postgresql import asyncpg as asyncpg_dialect

from tests.fakes.orm import FakeConnection, FakeResult
from vibey.infrastructure.bootstrap.contracts.outbox_message import OutboxMessage
from vibey.infrastructure.bootstrap.repositories.async_outbox import AsyncOutbox
from vibey.infrastructure.bootstrap.repositories.interfaces.async_outbox_interface import (
    AsyncOutboxInterface,
)
from vibey.infrastructure.bootstrap.repositories.interfaces.outbox_table_interface import (
    OutboxTableInterface,
)
from vibey.infrastructure.bootstrap.repositories.outbox import Outbox
from vibey.infrastructure.bootstrap.repositories.outbox_table import OutboxTable
from vibey.infrastructure.bootstrap.services.async_outbox_drainer import AsyncOutboxDrainer
from vibey.infrastructure.bootstrap.services.counters import Counters
from vibey.infrastructure.bootstrap.services.interfaces.async_outbox_drainer_interface import (
    AsyncOutboxDrainerInterface,
)

_COLUMNS = {
    "id": False,
    "idempotency_key": False,
    "payload": False,
    "status": False,
    "attempt_count": False,
    "last_error": True,
    "created_at": False,
    "sent_at": True,
}


def _sql(statement: Any) -> str:
    return " ".join(str(statement.compile(dialect=asyncpg_dialect.dialect())).split())


def _params(statement: Any) -> dict[str, Any]:
    return dict(statement.compile(dialect=asyncpg_dialect.dialect()).params)


def _row(payload: object, *, created: int = 0, key: str = "k") -> dict[str, object]:
    return {
        "id": uuid4(),
        "idempotency_key": key,
        "payload": payload,
        "status": "sending",
        "attempt_count": 0,
        "last_error": None,
        "created_at": datetime(2026, 1, 1, tzinfo=UTC) + timedelta(seconds=created),
        "sent_at": None,
    }


def _counter(name: str) -> int:
    return Counters.counter_snapshot().get(name, 0)


def test_the_untracked_table_matches_the_outbox_ddl() -> None:
    table = OutboxTable().build()

    assert {c.name: bool(c.nullable) for c in table.columns} == _COLUMNS
    assert table.name == "outbox"
    assert not [c for c in table.constraints if isinstance(c, CheckConstraint)]


def test_the_tracked_table_adds_claimed_at_and_a_named_check() -> None:
    table = OutboxTable().build("job_outbox", tracked=True)

    assert {c.name for c in table.columns} == {*_COLUMNS, "claimed_at"}
    checks = [c.name for c in table.constraints if isinstance(c, CheckConstraint)]
    assert checks == ["job_outbox_status"]


def test_building_the_same_table_twice_does_not_collide() -> None:
    builder = OutboxTable()
    metadata = MetaData()

    assert builder.build() is not builder.build()
    assert builder.build("o", metadata=metadata).metadata is metadata


@pytest.mark.parametrize("build", [True, False])
def test_a_bad_identifier_is_refused(build: bool) -> None:
    with pytest.raises(ValueError, match="Invalid SQL identifier"):
        if build:
            OutboxTable().build("x; drop table y")
        else:
            AsyncOutbox(FakeConnection([]), table="x; drop table y")


async def test_enqueue_reports_insert_versus_conflict_and_counts_only_inserts() -> None:
    conn = FakeConnection([FakeResult(rowcount=1), FakeResult(rowcount=0)])
    outbox = AsyncOutbox(conn)
    before = _counter("outbox.enqueued")

    assert await outbox.enqueue("k1", {"a": 1}) is True
    assert await outbox.enqueue("k1", {"a": 1}) is False

    assert "ON CONFLICT (idempotency_key) DO NOTHING" in _sql(conn.statements[0])
    assert _params(conn.statements[0])["payload"] == {"a": 1}
    assert _counter("outbox.enqueued") == before + 1


@pytest.mark.parametrize("tracked", [True, False])
async def test_claim_batch_skips_locked_rows_and_stamps_only_when_tracking(
    tracked: bool,
) -> None:
    second, first = _row('{"n": 2}', created=2, key="b"), _row({"n": 1}, created=1, key="a")
    conn = FakeConnection([FakeResult([second, first])])
    before = _counter("outbox.claimed")

    messages = await AsyncOutbox(conn, track_claims=tracked).claim_batch(5, max_attempts=3)

    sql = _sql(conn.statements[0])
    assert "FOR UPDATE SKIP LOCKED" in sql
    assert "ORDER BY" in sql and "LIMIT" in sql and "RETURNING" in sql
    assert ("claimed_at=" in sql) is tracked
    assert [(m.idempotency_key, m.payload) for m in messages] == [
        ("a", {"n": 1}),
        ("b", {"n": 2}),
    ]
    assert messages[0].id == str(first["id"])
    assert _counter("outbox.claimed") == before + 2


async def test_mark_sent_sets_the_status_and_the_instant() -> None:
    conn = FakeConnection([])
    msg_id = str(uuid4())

    await AsyncOutbox(conn).mark_sent(msg_id)

    sql = _sql(conn.statements[0])
    assert "sent_at=now()" in sql and "status=" in sql
    assert "sent" in _params(conn.statements[0]).values()
    assert UUID(msg_id) in _params(conn.statements[0]).values()


@pytest.mark.parametrize("tracked", [True, False])
async def test_mark_failed_counts_truncates_and_fails_at_the_bound(tracked: bool) -> None:
    conn = FakeConnection([])

    await AsyncOutbox(conn, track_claims=tracked).mark_failed(
        str(uuid4()), "e" * 3000, max_attempts=4
    )

    sql = _sql(conn.statements[0])
    values = list(_params(conn.statements[0]).values())
    assert "CASE WHEN" in sql and "attempt_count" in sql
    assert ("claimed_at=" in sql) is tracked
    assert "e" * 2000 in values and "e" * 2001 not in values
    assert 4 in values


async def test_reclaim_needs_claim_tracking() -> None:
    with pytest.raises(ValueError, match="track_claims"):
        await AsyncOutbox(FakeConnection([])).reclaim_stale(timedelta(minutes=1))


async def test_reclaim_returns_the_number_of_rows_put_back() -> None:
    conn = FakeConnection([FakeResult(rowcount=3)])
    before = _counter("outbox.reclaimed")

    count = await AsyncOutbox(conn, track_claims=True).reclaim_stale(timedelta(minutes=5))

    assert count == 3
    assert timedelta(minutes=5) in _params(conn.statements[0]).values()
    assert _counter("outbox.reclaimed") == before + 3


async def test_the_drainer_marks_what_was_sent_and_what_failed_and_never_raises() -> None:
    conn = FakeConnection([FakeResult([_row({"n": 1}, key="a"), _row({"n": 2}, created=1)])])
    sent: list[str] = []

    async def sender(message: OutboxMessage) -> None:
        if message.payload["n"] == 2:
            raise RuntimeError("broker down")
        sent.append(message.idempotency_key)

    count = await AsyncOutboxDrainer(AsyncOutbox(conn), sender).drain(10)

    assert (count, sent) == (1, ["a"])
    assert "sent_at=now()" in _sql(conn.statements[1])
    assert "broker down" in _params(conn.statements[2]).values()


async def test_the_drainer_lets_cancellation_through() -> None:
    conn = FakeConnection([FakeResult([_row({})])])

    async def sender(message: OutboxMessage) -> None:
        raise asyncio.CancelledError

    with pytest.raises(asyncio.CancelledError):
        await AsyncOutboxDrainer(AsyncOutbox(conn), sender).drain(1)
    assert len(conn.statements) == 1


def test_the_classes_satisfy_their_interfaces() -> None:
    outbox = AsyncOutbox(FakeConnection([]))

    async def sender(message: OutboxMessage) -> None: ...

    assert isinstance(OutboxTable(), OutboxTableInterface)
    assert isinstance(outbox, AsyncOutboxInterface)
    assert isinstance(AsyncOutboxDrainer(outbox, sender), AsyncOutboxDrainerInterface)
    assert Outbox.OUTBOX_DDL.count("\n    ") == len(_COLUMNS)
