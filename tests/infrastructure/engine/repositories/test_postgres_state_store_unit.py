# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`PostgresStateStore` with no server (#437): the order it writes in, and when it refuses."""

import json

import pytest
from sqlalchemy.dialects import postgresql
from sqlalchemy.exc import DBAPIError

from tests.fakes.orm import FakeOrm, FakeResult
from vibey.domain.engine.models.row_change import RowChange
from vibey.domain.engine.models.state_moved import StateMoved
from vibey.domain.engine.services.snapshot_codec import SnapshotCodec
from vibey.domain.engine.services.snapshot_diff import SnapshotDiff
from vibey.domain.engine.services.table_spec import TableSpec
from vibey.infrastructure.engine.repositories.postgres_state_store import PostgresStateStore

PARENT = TableSpec("event", ("id",), deferred=("parent",), sequences=(("id", "event_id_seq"),))
LINK = TableSpec("link", ("a", "b"))
SPECS = (PARENT, LINK)
KEY = SnapshotCodec(SPECS).key


def _store(orm: FakeOrm) -> PostgresStateStore:
    return PostgresStateStore("postgresql://db", specs=SPECS, open_orm=lambda dsn: orm)  # type: ignore[arg-type,return-value]


def _columns(*writable: str, generated: str = "") -> FakeResult:
    rows = [{"name": name, "generated": False} for name in writable]
    if generated:
        rows.append({"name": generated, "generated": True})
    return FakeResult(rows)


def _rows(*rows: dict[str, object]) -> FakeResult:
    return FakeResult([json.dumps(row) for row in rows])  # type: ignore[misc]


def _sql(orm: FakeOrm) -> list[str]:
    return [
        str(each.compile(dialect=postgresql.dialect())).split()[0]  # type: ignore[attr-defined]
        for each in orm.connection.statements
    ]


def test_the_store_needs_a_database_and_a_lock_timeout() -> None:
    with pytest.raises(ValueError, match="needs a database"):
        PostgresStateStore("")
    with pytest.raises(ValueError, match="at least 1 ms"):
        PostgresStateStore("postgresql://db", lock_timeout_ms=0)


async def test_a_snapshot_reads_every_table_in_one_read_only_view() -> None:
    orm = FakeOrm(
        FakeResult(),
        FakeResult(),
        FakeResult(["0001_a"]),  # type: ignore[list-item]
        _columns("id", "parent", generated="digest"),
        FakeResult(),  # no sealed segment is short of raw rows
        _rows({"id": 1, "parent": None}),
        _columns("a", "b"),
        _rows(),
    )

    snapshot = await _store(orm).snapshot()

    assert orm.connection.options == {
        "isolation_level": "REPEATABLE READ",
        "postgresql_readonly": True,
    }
    built = SnapshotCodec(SPECS).build(["0001_a"], {"event": [{"id": 1, "parent": None}]})
    assert snapshot == built
    assert orm.disposed


async def test_an_apply_writes_parents_first_and_advances_past_what_it_wrote() -> None:
    changed = {"id": 2, "parent": 1}
    gone = {"a": 1, "b": 2}
    diff = SnapshotDiff(
        (
            RowChange("event", KEY(PARENT, changed), None, changed),
            RowChange("link", KEY(LINK, gone), gone, None),
        )
    )
    orm = FakeOrm(
        *[FakeResult() for _ in range(5)],
        _columns("id", "parent"),
        _columns("a", "b"),
        _rows(),
        _rows(gone),
    )

    await _store(orm).apply(diff)

    assert _sql(orm)[-7:] == ["SELECT", "SELECT", "INSERT", "UPDATE", "DELETE", "INSERT", "SELECT"]
    assert orm.connection.parameters[-4] is not None


async def test_a_key_only_table_is_inserted_and_left_alone_on_conflict() -> None:
    row = {"a": 1, "b": 2}
    orm = FakeOrm(*[FakeResult() for _ in range(4)], _columns("a", "b"), _rows())

    await _store(orm).apply(SnapshotDiff((RowChange("link", KEY(LINK, row), None, row),)))

    assert "DO NOTHING" in str(
        orm.connection.statements[-1].compile(dialect=postgresql.dialect())  # type: ignore[attr-defined]
    )


async def test_a_row_that_changed_since_the_read_writes_nothing() -> None:
    before, after = {"a": 1, "b": 2}, {"a": 1, "b": 2, "c": 3}
    orm = FakeOrm(*[FakeResult() for _ in range(4)], _columns("a", "b"), _rows())

    with pytest.raises(StateMoved, match="changed here"):
        await _store(orm).apply(SnapshotDiff((RowChange("link", KEY(LINK, after), before, after),)))

    assert "INSERT" not in _sql(orm)


@pytest.mark.parametrize(("sqlstate", "raised"), [("55P03", StateMoved), ("42501", DBAPIError)])
async def test_a_busy_database_is_a_merge_again_and_another_error_is_itself(
    sqlstate: str, raised: type[Exception]
) -> None:
    original = Exception("no")
    original.sqlstate = sqlstate  # type: ignore[attr-defined]
    orm = FakeOrm(DBAPIError("SELECT", {}, original))
    row = {"a": 1, "b": 2}

    with pytest.raises(raised):
        await _store(orm).apply(SnapshotDiff((RowChange("link", KEY(LINK, row), None, row),)))


async def test_an_empty_diff_opens_nothing() -> None:
    orm = FakeOrm()

    await _store(orm).apply(SnapshotDiff())

    assert orm.connection.statements == [] and not orm.disposed


async def test_the_watermark_is_read_moved_and_forgotten() -> None:
    orm = FakeOrm(FakeResult(scalar="abc"), FakeResult(), FakeResult(), FakeResult())
    store = _store(orm)

    assert await store.base("origin") == "abc"
    assert await store.base("origin") is None
    await store.set_base("origin", "def")
    await store.set_base("origin", None)

    assert _sql(orm) == ["SELECT", "SELECT", "INSERT", "DELETE"]


async def test_a_database_is_empty_only_when_every_synced_table_is() -> None:
    assert await _store(FakeOrm()).is_empty()
    assert not await _store(FakeOrm(FakeResult(scalar=True))).is_empty()
