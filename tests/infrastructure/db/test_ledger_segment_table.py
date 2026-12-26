# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`ledger_segment` (#774): what a sealed segment row may hold, and that it is never rewritten."""

import hashlib
from uuid import UUID, uuid4

import asyncpg
import pytest
from sqlalchemy import delete, update

from vibey.infrastructure.engine.repositories.migration_catalog import MigrationCatalog
from vibey.infrastructure.engine.repositories.migrator import Migrator
from vibey.infrastructure.engine.repositories.orm_tables import OrmTables
from vibey.infrastructure.engine.repositories.postgres_orm import PostgresOrm

DATA = b"sealed segment bytes"
DIGEST = hashlib.sha256(DATA).hexdigest()
CODEC = "jsonl+zlib"
_INSERT = (
    "INSERT INTO ledger_segment (project_id, first_seq, last_seq, codec, digest, data) "
    "VALUES ($1, $2, $3, $4, $5, $6)"
)


async def _project(conn: asyncpg.Connection, database_url: str) -> UUID:
    await Migrator.apply_migrations(
        database_url, Migrator.discover_migrations(MigrationCatalog.packaged().directory)
    )
    return await conn.fetchval(
        "INSERT INTO project (name, repo_path, config) VALUES ('seg', '/tmp/seg', '{}') "
        "RETURNING id"
    )


async def test_a_segment_row_keeps_its_bytes_exactly(
    pg_conn: asyncpg.Connection, database_url: str
) -> None:
    project_id = await _project(pg_conn, database_url)
    await pg_conn.execute(_INSERT, project_id, 1, 3, CODEC, DIGEST, DATA)

    row = await pg_conn.fetchrow("SELECT * FROM ledger_segment WHERE project_id = $1", project_id)

    assert row is not None and row["sealed_at"] is not None
    assert (row["data"], row["digest"], row["codec"]) == (DATA, DIGEST, CODEC)
    assert (row["first_seq"], row["last_seq"]) == (1, 3)


@pytest.mark.parametrize(
    "statement",
    [
        "UPDATE ledger_segment SET codec = 'other'",
        "DELETE FROM ledger_segment",
        "TRUNCATE ledger_segment",
    ],
)
async def test_a_sealed_segment_is_never_rewritten(
    pg_conn: asyncpg.Connection, statement: str, database_url: str
) -> None:
    project_id = await _project(pg_conn, database_url)
    await pg_conn.execute(_INSERT, project_id, 1, 3, CODEC, DIGEST, DATA)

    with pytest.raises(asyncpg.InsufficientPrivilegeError, match="append-only"):
        await pg_conn.execute(statement)

    assert await pg_conn.fetchval("SELECT codec FROM ledger_segment") == CODEC


@pytest.mark.parametrize(
    ("first", "last", "codec", "digest", "constraint"),
    [
        (0, 1, CODEC, DIGEST, "ledger_segment_range"),
        (5, 4, CODEC, DIGEST, "ledger_segment_range"),
        (1, 1, CODEC, "abc", "ledger_segment_digest"),
        (1, 1, CODEC, DIGEST.upper(), "ledger_segment_digest"),
        (1, 1, "", DIGEST, "ledger_segment_codec"),
    ],
)
async def test_a_bad_segment_is_refused(
    pg_conn: asyncpg.Connection,
    first: int,
    last: int,
    codec: str,
    digest: str,
    constraint: str,
    database_url: str,
) -> None:
    project_id = await _project(pg_conn, database_url)

    with pytest.raises(asyncpg.CheckViolationError) as refused:
        await pg_conn.execute(_INSERT, project_id, first, last, codec, digest, DATA)

    assert refused.value.constraint_name == constraint


async def test_one_segment_per_first_seq_of_an_existing_project(
    pg_conn: asyncpg.Connection, database_url: str
) -> None:
    project_id = await _project(pg_conn, database_url)
    await pg_conn.execute(_INSERT, project_id, 1, 3, CODEC, DIGEST, DATA)

    with pytest.raises(asyncpg.UniqueViolationError):
        await pg_conn.execute(_INSERT, project_id, 1, 3, CODEC, DIGEST, DATA)
    with pytest.raises(asyncpg.ForeignKeyViolationError):
        await pg_conn.execute(_INSERT, uuid4(), 1, 1, CODEC, DIGEST, DATA)


@pytest.mark.parametrize("verb", ["update", "delete"])
async def test_the_orm_seam_cannot_rewrite_a_segment(
    pg_conn: asyncpg.Connection, database_url: str, verb: str
) -> None:
    project_id = await _project(pg_conn, database_url)
    await pg_conn.execute(_INSERT, project_id, 1, 3, CODEC, DIGEST, DATA)
    segments = OrmTables().table("ledger_segment")
    statement = (
        update(segments).values(codec="other") if verb == "update" else delete(segments)
    ).where(segments.c["project_id"] == project_id)
    orm = PostgresOrm.from_dsn(database_url)
    try:
        with pytest.raises(Exception, match="append-only"):
            async with orm.transaction() as conn:
                await conn.execute(statement)
    finally:
        await orm.dispose()

    assert await pg_conn.fetchval("SELECT codec FROM ledger_segment") == CODEC
