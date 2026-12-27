# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""PostgresStateStore: the database the state sync reads whole and changes row by row
(ADR-0086).

**Read.** Every synced table in one `REPEATABLE READ` view, each row as `to_jsonb` renders
it, in UTC and with the shortest exact float form, so the same row reads as the same JSON
on every machine and every server version vibey supports. Generated columns are left
out: they are derived, and cannot be written.

**Apply.** One transaction. Each changed row is locked and compared with what the sync
read; if any differs, a worker wrote it since, and the whole apply is rolled back with
`StateMoved`, so a sync never overwrites a write it did not see. Rows are written parents
first and deleted children first; a column that references its own table is written once
every row of that table is in. The ledger's next `seq` per project and every declared
sequence are then advanced past what was written, never back.

The sync writes tables the application role may not (ADR-0055), so it opens the ORM seam on
its own DSN (`VIBEY_STATE_PG_URL`), once per call. Table and column names come from the
declared tables and the catalog, never from a snapshot's text, and SQLAlchemy quotes them;
every value travels as a bound parameter. `LOCK TABLE` has no SQLAlchemy construct, so it is
the one statement written out.
"""

from __future__ import annotations

from collections.abc import AsyncIterator, Callable, Mapping, Sequence
from contextlib import asynccontextmanager
from typing import Any, Final, cast

from sqlalchemy import (
    ARRAY,
    ColumnElement,
    Text,
    bindparam,
    delete,
    exists,
    func,
    literal,
    literal_column,
    null,
    select,
    true,
    tuple_,
    update,
)
from sqlalchemy import cast as sql_cast
from sqlalchemy.dialects.postgresql import JSONB, REGCLASS, insert
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncConnection
from sqlalchemy.schema import DDL
from sqlalchemy.sql import column, quoted_name, table
from sqlalchemy.sql.expression import FromClause, TableClause
from sqlalchemy.sql.selectable import NamedFromClause

from vibey.application.engine.services.interfaces.state_store_interface import StateStoreInterface
from vibey.domain.engine.models.row_change import RowChange
from vibey.domain.engine.models.state_moved import StateMoved
from vibey.domain.engine.services.snapshot import Snapshot
from vibey.domain.engine.services.snapshot_codec import SnapshotCodec
from vibey.domain.engine.services.snapshot_diff import SnapshotDiff
from vibey.domain.engine.services.state_sync_support import Row, StateSyncSupport
from vibey.domain.engine.services.table_spec import TableSpec
from vibey.infrastructure.engine.repositories.interfaces.postgres_orm_interface import (
    PostgresOrmInterface,
)
from vibey.infrastructure.engine.repositories.interfaces.postgres_state_store_interface import (
    PostgresStateStoreInterface,
)
from vibey.infrastructure.engine.repositories.interfaces.tiered_event_table_interface import (
    TieredEventTableInterface,
)
from vibey.infrastructure.engine.repositories.orm_tables import OrmTables
from vibey.infrastructure.engine.repositories.postgres_orm import PostgresOrm
from vibey.infrastructure.engine.repositories.tiered_event_table import TieredEventTable


class PostgresStateStore(PostgresStateStoreInterface, StateStoreInterface):
    """Implements `application/interfaces/state_sync.py::StateStore`."""

    Open = Callable[[str], PostgresOrmInterface]

    LOCK_TIMEOUT_MS: Final = 10_000

    # `deadlock_detected` and `lock_not_available`: a worker holds what the apply needs.
    BUSY: Final[frozenset[str]] = frozenset({"40P01", "55P03"})

    @staticmethod
    def quote(name: str) -> str:
        """A SQL identifier, quoted. Module-level: shared by the store's every statement and
        its tests, with no state of its own."""
        return '"' + name.replace('"', '""') + '"'

    def __init__(
        self,
        dsn: str,
        *,
        specs: Sequence[TableSpec] = StateSyncSupport.TABLES,
        open_orm: PostgresStateStore.Open = PostgresOrm.from_dsn,
        lock_timeout_ms: int = LOCK_TIMEOUT_MS,
        tiered: TieredEventTableInterface | None = None,
    ) -> None:
        if lock_timeout_ms < 1:
            raise ValueError("the lock timeout is at least 1 ms")
        if not dsn:
            raise ValueError(
                "the state sync needs a database: set VIBEY_STATE_PG_URL or VIBEY_PG_URL"
            )
        self._dsn = dsn
        self._specs = tuple(specs)
        self._codec = SnapshotCodec(self._specs)
        self._open = open_orm
        self._lock_timeout = f"{int(lock_timeout_ms)}ms"
        self._tiered = tiered or TieredEventTable()

    @asynccontextmanager
    async def _seam(self) -> AsyncIterator[PostgresOrmInterface]:
        orm = self._open(self._dsn)
        try:
            yield orm
        finally:
            await orm.dispose()

    @staticmethod
    async def _setting(conn: AsyncConnection, name: str, value: str) -> None:
        """`SET LOCAL`, with the value bound."""
        await conn.execute(select(func.set_config(name, value, true())))

    @staticmethod
    async def _session(conn: AsyncConnection) -> None:
        await PostgresStateStore._setting(conn, "TimeZone", "UTC")
        await PostgresStateStore._setting(conn, "extra_float_digits", "1")

    @staticmethod
    def _table(name: str, columns: Sequence[str] = ()) -> TableClause:
        """A declared table as SQLAlchemy sees it, every identifier quoted."""
        return table(quoted_name(name, True), *(column(quoted_name(c, True)) for c in columns))

    @staticmethod
    async def _columns(conn: AsyncConnection, name: str) -> tuple[list[str], list[str]]:
        """The table's writable columns and its generated ones, in table order."""
        attribute = table(
            "pg_attribute",
            column("attname"),
            column("attgenerated"),
            column("attrelid"),
            column("attnum"),
            column("attisdropped"),
            schema="pg_catalog",
        )
        relation = sql_cast(literal(PostgresStateStore.quote(name), Text), REGCLASS)
        statement = (
            select(
                attribute.c.attname.label("name"),
                (attribute.c.attgenerated != literal_column("''")).label("generated"),
            )
            .where(
                attribute.c.attrelid == relation,
                attribute.c.attnum > 0,
                ~attribute.c.attisdropped,
            )
            .order_by(attribute.c.attnum)
        )
        rows = (await conn.execute(statement)).mappings().all()
        writable = [str(r["name"]) for r in rows if not r["generated"]]
        generated = [str(r["name"]) for r in rows if r["generated"]]
        return writable, generated

    @staticmethod
    def _as_json(source: NamedFromClause, generated: Sequence[str]) -> ColumnElement[Any]:
        """The whole row as `to_jsonb` renders it, less its generated columns, as text."""
        whole = func.to_jsonb(source.table_valued(), type_=JSONB)
        return sql_cast(
            whole.op("-", return_type=JSONB)(literal(list(generated), ARRAY(Text))), Text
        ).label("row")

    async def snapshot(self) -> Snapshot:
        versions = self._table("schema_migration", ("version",))
        async with self._seam() as orm, orm.connect() as raw:
            conn = await raw.execution_options(
                isolation_level="REPEATABLE READ", postgresql_readonly=True
            )
            async with conn.begin():
                await self._session(conn)
                ordered = select(versions.c["version"]).order_by(versions.c["version"])
                schema = [str(v) for v in (await conn.scalars(ordered)).all()]
                tables: dict[str, list[Row]] = {}
                for spec in self._specs:
                    writable, generated = await self._columns(conn, spec.name)
                    source: NamedFromClause = self._table(spec.name, writable)
                    if spec.name == "event":
                        # The ledger is exported whole: sealed records with no raw row too.
                        held = await self._tiered.events(conn, None)
                        if held is not OrmTables().table("event"):
                            source = cast(NamedFromClause, held)
                    found = await conn.scalars(select(self._as_json(source, generated)))
                    tables[spec.name] = [self._row(text) for text in found.all()]
                return self._codec.build(schema, tables)

    @staticmethod
    def _row(text: str) -> Row:
        return cast(Row, StateSyncSupport.canonical().loads(text))

    async def apply(self, diff: SnapshotDiff) -> None:
        if diff.empty:
            return
        touched = [
            (spec, [c for c in diff.changes if c.table == spec.name]) for spec in self._specs
        ]
        touched = [(spec, changes) for spec, changes in touched if changes]
        try:
            async with self._seam() as orm, orm.transaction() as conn:
                await self._session(conn)
                await self._setting(conn, "lock_timeout", self._lock_timeout)
                # Writers wait, briefly, while the apply runs: nothing it checked can
                # change before it writes (readers never wait).
                for spec, _ in touched:
                    await conn.execute(self._lock(spec.name))
                columns = {spec.name: await self._columns(conn, spec.name) for spec, _ in touched}
                for spec, changes in touched:
                    await self._guard(conn, spec, changes, columns[spec.name])
                for spec, changes in touched:
                    await self._upsert(conn, spec, changes, columns[spec.name][0])
                for spec, changes in reversed(touched):
                    await self._delete(conn, spec, changes, columns[spec.name][0])
                await self._advance(conn, {spec.name for spec, _ in touched})
        except DBAPIError as busy:
            if getattr(busy.orig, "sqlstate", None) not in self.BUSY:
                raise
            raise StateMoved(f"the database was busy while the sync applied ({busy})") from busy

    def _lock(self, name: str) -> DDL:
        # `DDL` reads `%` as a substitution marker.
        quoted = self.quote(name).replace("%", "%%")
        return DDL(f"LOCK TABLE {quoted} IN SHARE ROW EXCLUSIVE MODE")  # type: ignore[no-untyped-call]

    @staticmethod
    def _records(
        function: str, spec: TableSpec, document: ColumnElement[Any], writable: Sequence[str]
    ) -> FromClause:
        """`document` read as rows of `spec`'s table, by `jsonb_populate_record(set)`."""
        row_type: ColumnElement[Any] = literal_column(
            f"NULL::{PostgresStateStore.quote(spec.name)}"
        )
        populate = getattr(func, function)(row_type, sql_cast(document, JSONB))
        return cast(FromClause, populate.table_valued(*writable))

    @staticmethod
    def _keyed(spec: TableSpec, target: TableClause, source: FromClause) -> ColumnElement[bool]:
        """`(k1, k2) IN (SELECT k1, k2 FROM <source>)`."""
        keys = tuple_(*(target.c[k] for k in spec.key))
        return keys.in_(select(*(source.c[k] for k in spec.key)))

    async def _guard(
        self,
        conn: AsyncConnection,
        spec: TableSpec,
        changes: list[RowChange],
        columns: tuple[list[str], list[str]],
    ) -> None:
        """Every changed row is still what the sync read, or nothing is written."""
        writable, generated = columns
        rows = [c.before if c.before is not None else c.after for c in changes]
        document = StateSyncSupport.canonical().dumps([dict(r) for r in rows if r is not None])
        target = self._table(spec.name, writable)
        source = self._records("jsonb_populate_recordset", spec, literal(document, Text), writable)
        statement = select(self._as_json(target, generated)).where(
            self._keyed(spec, target, source)
        )
        found = (await conn.scalars(statement)).all()
        current = {self._codec.key(spec, row): row for row in (self._row(t) for t in found)}
        for change in changes:
            if current.get(change.key) != change.before:
                raise StateMoved(
                    f"{spec.name} {change.key} changed here while the sync was merging; it "
                    "will merge again"
                )

    @staticmethod
    def _documents(rows: Sequence[Mapping[str, Any]]) -> list[dict[str, str]]:
        return [{"document": StateSyncSupport.canonical().dumps(dict(row))} for row in rows]

    async def _upsert(
        self,
        conn: AsyncConnection,
        spec: TableSpec,
        changes: list[RowChange],
        writable: list[str],
    ) -> None:
        rows = self._documents([c.after for c in changes if c.after is not None])
        if not rows:
            return
        target = self._table(spec.name, writable)
        source = self._records(
            "jsonb_populate_record", spec, bindparam("document", type_=Text), writable
        )
        statement = insert(target).from_select(
            [target.c[c] for c in writable],
            select(*(null() if c in spec.deferred else source.c[c] for c in writable)),
        )
        keys = [target.c[k] for k in spec.key]
        sets = {
            c: null() if c in spec.deferred else statement.excluded[c]
            for c in writable
            if c not in spec.key
        }
        if sets:
            statement = statement.on_conflict_do_update(index_elements=keys, set_=sets)
        else:
            statement = statement.on_conflict_do_nothing(index_elements=keys)
        await conn.execute(statement, rows)
        for name in spec.deferred:
            written = (
                update(target)
                .values({name: select(source.c[name]).scalar_subquery()})
                .where(self._keyed(spec, target, source))
            )
            await conn.execute(written, rows)

    async def _delete(
        self,
        conn: AsyncConnection,
        spec: TableSpec,
        changes: list[RowChange],
        writable: list[str],
    ) -> None:
        rows = self._documents(
            [c.before for c in changes if c.after is None and c.before is not None]
        )
        if rows:
            target = self._table(spec.name, writable)
            source = self._records(
                "jsonb_populate_record", spec, bindparam("document", type_=Text), writable
            )
            await conn.execute(delete(target).where(self._keyed(spec, target, source)), rows)

    async def _advance(self, conn: AsyncConnection, tables: set[str]) -> None:
        """The ledger's next seq, and every declared sequence, past what was written."""
        if "event" in tables:
            mapped = OrmTables()
            events = mapped.table("event")
            counters = mapped.table("event_seq")
            past = insert(counters).from_select(
                ["project_id", "next_seq"],
                select(events.c["project_id"], func.max(events.c["seq"]) + 1).group_by(
                    events.c["project_id"]
                ),
            )
            await conn.execute(
                past.on_conflict_do_update(
                    index_elements=[counters.c["project_id"]],
                    set_={
                        "next_seq": func.greatest(counters.c["next_seq"], past.excluded["next_seq"])
                    },
                )
            )
        for spec in self._specs:
            if spec.name not in tables:
                continue
            for name, sequence in spec.sequences:
                current = self._table(sequence, ("last_value",))
                written = self._table(spec.name, (name,))
                highest = select(func.max(written.c[name]).label("v")).subquery("m")
                relation = sql_cast(literal(self.quote(sequence), Text), REGCLASS)
                await conn.execute(
                    select(
                        func.setval(
                            relation, func.greatest(current.c["last_value"], highest.c["v"])
                        )
                    )
                    .select_from(current.join(highest, true()))
                    .where(highest.c["v"].is_not(None))
                )

    async def base(self, remote: str) -> str | None:
        synced = self._table("state_sync", ("remote", "base_commit"))
        async with self._seam() as orm, orm.connect() as conn:
            found = await conn.scalar(
                select(synced.c["base_commit"]).where(synced.c["remote"] == remote)
            )
        return None if found is None else str(found)

    async def set_base(self, remote: str, commit: str | None) -> None:
        synced = self._table("state_sync", ("remote", "base_commit", "synced_at"))
        async with self._seam() as orm, orm.transaction() as conn:
            if commit is None:
                await conn.execute(delete(synced).where(synced.c["remote"] == remote))
                return
            statement = insert(synced).values(remote=remote, base_commit=commit)
            await conn.execute(
                statement.on_conflict_do_update(
                    index_elements=[synced.c["remote"]],
                    set_={
                        "base_commit": statement.excluded["base_commit"],
                        "synced_at": func.now(),
                    },
                    where=synced.c["base_commit"] != statement.excluded["base_commit"],
                )
            )

    async def is_empty(self) -> bool:
        async with self._seam() as orm, orm.connect() as conn:
            for spec in self._specs:
                if await conn.scalar(
                    select(exists(select(literal(1)).select_from(self._table(spec.name))))
                ):
                    return False
        return True
