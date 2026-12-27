# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The in-memory `PostgresOrm`: it interprets statements, keeps the schema's rules, and
refuses by name what it does not interpret."""

import re
from datetime import UTC, datetime
from pathlib import Path

import pytest
from sqlalchemy import (
    CheckConstraint,
    Column,
    ForeignKey,
    Integer,
    MetaData,
    Table,
    Text,
    UniqueConstraint,
    delete,
    func,
    insert,
    literal_column,
    select,
    text,
    update,
)
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.exc import IntegrityError

from tests.fakes.db import InMemoryDatabase, InMemoryOrm
from tests.fakes.db_checks import CHECKS, NOT_MODELLED
from vibey.infrastructure.engine.repositories.migration_catalog import MigrationCatalog
from vibey.infrastructure.engine.repositories.orm_tables import OrmTables

NOW = datetime(2026, 1, 2, 3, 4, 5, tzinfo=UTC)

_meta = MetaData()
_owner = Table("owner", _meta, Column("id", Integer, primary_key=True))
_thing = Table(
    "thing",
    _meta,
    Column("id", Integer, primary_key=True),
    Column("owner_id", Integer, ForeignKey("owner.id", ondelete="CASCADE")),
    Column("name", Text, nullable=False),
    Column("kind", Text, nullable=False, server_default=text("'plain'")),
    Column("n", Integer, nullable=False, server_default=text("0")),
    Column("seen_at", Text, server_default=text("now()")),
    Column("note", Text),
    UniqueConstraint("name", name="thing_name"),
    CheckConstraint("n >= 0", name="thing_n"),
)


def _orm() -> InMemoryOrm:
    database = InMemoryDatabase(
        tables=(_owner, _thing),
        checks={"thing_n": ("thing", lambda row: row["n"] >= 0)},
        partial_indexes={},
        now=lambda: NOW,
    )
    return InMemoryOrm(database)


async def _add(orm: InMemoryOrm, *rows: dict[str, object]) -> None:
    async with orm.transaction() as conn:
        for row in rows:
            await conn.execute(insert(_thing).values(**row))


async def _names(orm: InMemoryOrm, statement: object) -> list[str]:
    async with orm.connect() as conn:
        return list((await conn.execute(statement)).scalars())


async def test_insert_select_where_order_limit() -> None:
    orm = _orm()
    await _add(
        orm,
        {"id": 1, "name": "b", "n": 2},
        {"id": 2, "name": "a", "n": 2, "note": "x"},
        {"id": 3, "name": "c", "n": 1},
    )
    c = _thing.c
    base = select(c["name"])

    assert await _names(orm, base.where(c["n"] == 2).order_by(c["name"])) == ["a", "b"]
    assert await _names(orm, base.order_by(c["n"].desc(), c["name"].asc()).limit(2)) == ["a", "b"]
    assert await _names(orm, base.order_by(c["id"]).offset(1)) == ["a", "c"]
    # PostgreSQL's default: NULLs last ascending, first descending.
    assert await _names(orm, base.order_by(c["note"], c["id"])) == ["a", "b", "c"]
    assert await _names(orm, base.order_by(c["note"].desc(), c["id"])) == ["b", "c", "a"]
    assert await _names(orm, base.order_by(c["note"].desc().nulls_last(), c["id"])) == [
        "a",
        "b",
        "c",
    ]
    assert await _names(orm, base.order_by(c["note"].asc().nulls_first(), c["id"])) == [
        "b",
        "c",
        "a",
    ]


async def test_predicates_follow_sql_three_valued_logic() -> None:
    orm = _orm()
    await _add(orm, {"id": 1, "name": "ab", "note": "Hello"}, {"id": 2, "name": "cd", "n": 5})
    c = _thing.c
    base = select(c["name"]).order_by(c["id"])

    async def found(*clauses: object) -> list[str]:
        return await _names(orm, base.where(*clauses))

    assert await found(c["note"] != "zz") == ["ab"]
    assert await found(~(c["note"] == "zz")) == ["ab"]
    assert await found(c["note"].is_(None)) == ["cd"]
    assert await found(c["note"].is_not(None)) == ["ab"]
    assert await found(c["note"].is_not_distinct_from(None)) == ["cd"]
    assert await found(c["note"].is_distinct_from(None)) == ["ab"]
    assert await found(c["n"].in_([5, 7])) == ["cd"]
    assert await found(c["n"].not_in([5])) == ["ab"]
    assert await found(c["n"].between(1, 9)) == ["cd"]
    assert await found((c["n"] < 1) | (c["n"] > 4)) == ["ab", "cd"]
    assert await found((c["n"] <= 0) & (c["n"] >= 0)) == ["ab"]
    assert await found(c["name"].like("a%")) == ["ab"]
    assert await found(c["name"].not_like("a_")) == ["cd"]
    assert await found(c["note"].ilike("hel%")) == ["ab"]
    assert await found(c["note"] != literal_column("'Hello'")) == []


async def test_primary_key_and_unique_violations_raise_integrity_error() -> None:
    orm = _orm()
    await _add(orm, {"id": 1, "name": "a"})

    for row in ({"id": 1, "name": "b"}, {"id": 2, "name": "a"}):
        with pytest.raises(IntegrityError) as raised:
            await _add(orm, row)
        assert raised.value.orig.__cause__.sqlstate == "23505"


async def test_foreign_keys_and_checks_are_kept() -> None:
    orm = _orm()
    with pytest.raises(IntegrityError) as missing:
        await _add(orm, {"id": 1, "name": "a", "owner_id": 9})
    assert missing.value.orig.__cause__.sqlstate == "23503"
    with pytest.raises(IntegrityError) as negative:
        await _add(orm, {"id": 1, "name": "a", "n": -1})
    assert negative.value.orig.__cause__.constraint_name == "thing_n"


async def test_not_null_and_defaults() -> None:
    orm = _orm()
    with pytest.raises(IntegrityError) as raised:
        await _add(orm, {"id": 1})
    assert raised.value.orig.__cause__.sqlstate == "23502"

    await _add(orm, {"id": 1, "name": "a"})
    async with orm.connect() as conn:
        row = (await conn.execute(select(_thing))).mappings().one()
    assert (row["kind"], row["n"], row["seen_at"], row["note"]) == ("plain", 0, NOW, None)


async def test_rollback_restores_and_commit_keeps() -> None:
    orm = _orm()
    count = select(func.count()).select_from(_thing)

    with pytest.raises(RuntimeError):
        async with orm.transaction() as conn:
            await conn.execute(insert(_thing).values(id=1, name="a"))
            raise RuntimeError("die")
    async with orm.connect() as conn:
        assert await conn.scalar(count) == 0
        await conn.execute(insert(_thing).values(id=2, name="b"))
        assert conn.in_transaction()
        await conn.commit()
        await conn.execute(insert(_thing).values(id=3, name="c"))
        await conn.rollback()
        await conn.execute(insert(_thing).values(id=4, name="d"))
    async with orm.autocommit() as conn:
        await conn.execute(insert(_thing).values(id=5, name="e"))
        assert await conn.scalar(count) == 2
    await orm.dispose()
    assert orm.disposed


async def test_nested_unit_behaves_like_a_savepoint() -> None:
    orm = _orm()
    async with orm.transaction() as outer:
        await outer.execute(insert(_thing).values(id=1, name="a"))
        with pytest.raises(RuntimeError):
            async with orm.transaction() as inner:
                await inner.execute(insert(_thing).values(id=2, name="b"))
                raise RuntimeError("die")
    async with orm.connect() as conn:
        assert (await conn.execute(select(_thing.c["id"]))).scalars().all() == [1]


async def test_update_returning_and_delete() -> None:
    orm = _orm()
    async with orm.transaction() as conn:
        await conn.execute(insert(_owner).values(id=7))
        await conn.execute(insert(_thing).values(id=1, name="a", owner_id=7))
        statement = (
            update(_thing)
            .where(_thing.c["id"] == 1)
            .values(n=_thing.c["n"] + 3, note=func.coalesce(_thing.c["note"], "new"))
            .returning(_thing.c["n"], _thing.c["note"])
        )
        result = await conn.execute(statement)
        assert result.rowcount == 1
        assert result.first() == (3, "new")
        assert (await conn.execute(statement.where(_thing.c["id"] == 2))).first() is None
        gone = await conn.execute(delete(_owner).where(_owner.c["id"] == 7))
        assert gone.rowcount == 1
        assert await conn.scalar(select(func.count()).select_from(_thing)) == 0


async def test_on_conflict_do_nothing_and_do_update() -> None:
    orm = _orm()
    c = _thing.c
    first = pg_insert(_thing).values(id=1, name="a", n=1)
    skip = first.on_conflict_do_nothing(index_elements=[c["name"]]).returning(c["id"])
    merge = pg_insert(_thing).values(id=2, name="a", n=9)
    merge = merge.on_conflict_do_update(
        index_elements=[c["name"]], set_={"n": merge.excluded["n"] + c["n"]}
    ).returning(c["id"], c["n"])

    async with orm.transaction() as conn:
        assert (await conn.execute(skip)).scalar_one() == 1
        assert (await conn.execute(skip)).scalar_one_or_none() is None
        assert (await conn.execute(merge)).one() == (1, 10)


async def test_insert_many_parameter_sets() -> None:
    orm = _orm()
    statement = insert(_thing).returning(_thing.c["id"])
    async with orm.transaction() as conn:
        done = await conn.execute(statement, [{"id": 1, "name": "a"}, {"id": 2, "name": "b"}])
        assert [row[0] for row in done] == [1, 2]
        await conn.execute(insert(_thing).values([{"id": 3, "name": "c"}]))
        assert await conn.scalar(select(func.count()).select_from(_thing)) == 3


async def test_group_by_count() -> None:
    orm = _orm()
    await _add(
        orm,
        {"id": 1, "name": "a", "kind": "x", "n": 4},
        {"id": 2, "name": "b", "kind": "x", "n": 6},
        {"id": 3, "name": "c", "kind": "y"},
    )
    c = _thing.c
    grouped = (
        select(c["kind"], func.count().label("total"), func.max(c["n"]), func.min(c["n"]))
        .group_by(c["kind"])
        .order_by(c["kind"])
    )
    async with orm.connect() as conn:
        assert (await conn.execute(grouped)).all() == [("x", 2, 6, 4), ("y", 1, 0, 0)]
        nothing = select(func.count(c["note"]), func.max(c["n"])).where(c["id"] == 99)
        assert (await conn.execute(nothing)).one() == (0, None)
        assert (await conn.scalars(select(func.now()).select_from(_thing))).all() == [NOW] * 3
        assert await conn.scalar(select(func.greatest(1, 4, None))) == 4


@pytest.mark.parametrize(
    "statement",
    [
        text("SELECT 1"),
        select(_thing).distinct(),
        select(_thing.c["id"]).join(_owner),
        select(_thing.c["id"], _owner.c["id"]),
        select(func.lower(_thing.c["name"])),
        select(_thing.c["name"].concat("x")),
    ],
)
async def test_an_uninterpreted_construct_names_itself(statement: object) -> None:
    orm = _orm()
    await _add(orm, {"id": 1, "name": "a"})
    async with orm.connect() as conn:
        with pytest.raises(NotImplementedError, match="InMemoryOrm does not interpret "):
            await conn.execute(statement)


async def test_orm_sessions_and_driver_connections_are_refused_by_name() -> None:
    orm = _orm()
    with pytest.raises(NotImplementedError, match="InMemoryOrm does not interpret ORM sessions"):
        async with orm.session():
            pytest.fail("a session must not open")
    async with orm.connect() as conn:
        with pytest.raises(NotImplementedError, match="driver connection"):
            await conn.get_raw_connection()
    assert orm.engine is not None


async def test_the_mapped_schema_is_the_default() -> None:
    orm = InMemoryOrm()
    projects = OrmTables().table("project")
    async with orm.transaction() as conn:
        row = (
            (
                await conn.execute(
                    insert(projects).values(name="p", repo_path="/r", config={}).returning(projects)
                )
            )
            .mappings()
            .one()
        )
    assert (row["phase"], row["cycle"], row["max_cycles"]) == ("intake", 1, 10)
    with pytest.raises(IntegrityError) as raised:
        async with orm.transaction() as conn:
            await conn.execute(insert(projects).values(name="q", repo_path="/r", config={}))
    assert raised.value.orig.__cause__.constraint_name == "project_repo_live_uniq"


_NAMED = re.compile(r"CONSTRAINT\s+(\w+)\s+CHECK", re.IGNORECASE)
_DROPPED = re.compile(r"DROP\s+CONSTRAINT\s+(\w+)", re.IGNORECASE)
_INLINE = re.compile(r"^\s*(\w+)\s+[\w\[\]]+[^,\n]*?\s+CHECK\s*\(", re.IGNORECASE)


def _migration_checks(directory: Path) -> set[str]:
    """Every live CHECK: a named one by its name, an inline one by `file:column`."""
    found: set[str] = set()
    for path in sorted(directory.glob("*.sql")):
        sql = "\n".join(line.split("--")[0] for line in path.read_text().splitlines())
        found |= set(_NAMED.findall(sql))
        found -= set(_DROPPED.findall(sql))
        for line in sql.splitlines():
            inline = _INLINE.match(line)
            if inline and inline.group(1).upper() not in ("ADD", "CONSTRAINT"):
                found.add(f"{path.name}:{inline.group(1)}")
    return found


def test_every_migration_check_is_modelled_or_declared() -> None:
    checks = _migration_checks(MigrationCatalog.packaged().directory)

    assert checks == set(CHECKS) | set(NOT_MODELLED)
    assert not set(CHECKS) & set(NOT_MODELLED)
    assert all(reason.strip() for reason in NOT_MODELLED.values())


@pytest.mark.parametrize(("present", "passes"), [(0, True), (3, False), (6, True)])
def test_a_segment_manifest_is_whole_or_absent(present: int, passes: bool) -> None:
    columns = (
        "plaintext_digest",
        "plaintext_bytes",
        "prev_link",
        "end_link",
        "chain_scheme",
        "event_digests",
    )
    row = {column: "x" if at < present else None for at, column in enumerate(columns)}

    assert CHECKS["ledger_segment_manifest"][1](row) is passes
