# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The `PostgresOrm` seam, in memory, as a small database (#437).

Unlike `tests/fakes/orm.py`, which plays back scripted results, this one interprets the
Core statements the repositories issue over rows it holds, keeping the mapped schema's
keys, defaults and constraints. What it does not interpret it refuses by name. It is not
PostgreSQL: one process, one transaction at a time, so concurrency, `SKIP LOCKED`, roles,
triggers and `text()` SQL remain questions only the `postgres` parameter can answer.
"""

import asyncio
import copy
import json
import re
from collections.abc import AsyncIterator, Callable, Iterator, Mapping, Sequence
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any
from uuid import uuid4

import asyncpg
from sqlalchemy import JSON, ForeignKeyConstraint, Numeric, Table, UniqueConstraint
from sqlalchemy.dialects.postgresql.dml import OnConflictDoNothing, OnConflictDoUpdate
from sqlalchemy.exc import IntegrityError
from sqlalchemy.sql import Delete, Insert, Select, Update, operators
from sqlalchemy.sql.elements import Null, UnaryExpression
from sqlalchemy.sql.functions import FunctionElement
from sqlalchemy.sql.visitors import iterate

from tests.fakes.db_checks import CHECKS, PARTIAL_INDEXES, Predicate
from tests.fakes.db_sql import AGGREGATES, SqlEvaluator
from vibey.infrastructure.engine.repositories.orm_models import OrmModels
from vibey.infrastructure.engine.repositories.orm_tables import OrmTables

type Rows = list[dict[str, Any]]


class MemoryResult:
    """Rows already fetched, read the way a SQLAlchemy result is read."""

    def __init__(
        self, keys: Sequence[str] = (), rows: Sequence[tuple[Any, ...]] = (), rowcount: int = 0
    ) -> None:
        self._keys = tuple(keys)
        self._rows = list(rows)
        self.rowcount = rowcount

    def __iter__(self) -> Iterator[Any]:
        return iter(self.all())

    def mappings(self) -> "MemoryMappings":
        return MemoryMappings([dict(zip(self._keys, row, strict=True)) for row in self._rows])

    def scalars(self) -> "MemoryMappings":
        return MemoryMappings([row[0] for row in self._rows])

    def all(self) -> list[Any]:
        return list(self._rows)

    def first(self) -> Any:
        return self._rows[0] if self._rows else None

    def one(self) -> Any:
        return MemoryMappings(self._rows).one()

    def scalar(self) -> Any:
        return self._rows[0][0] if self._rows else None

    def scalar_one(self) -> Any:
        return self.scalars().one()

    def scalar_one_or_none(self) -> Any:
        return self.scalars().one_or_none()


class MemoryMappings:
    """One flat sequence of answers: mappings, or scalars."""

    def __init__(self, items: list[Any]) -> None:
        self._items = items

    def __iter__(self) -> Iterator[Any]:
        return iter(self._items)

    def all(self) -> list[Any]:
        return list(self._items)

    def first(self) -> Any:
        return self._items[0] if self._items else None

    def one(self) -> Any:
        assert len(self._items) == 1, f"expected exactly one row, found {len(self._items)}"
        return self._items[0]

    def one_or_none(self) -> Any:
        assert len(self._items) <= 1, f"expected at most one row, found {len(self._items)}"
        return self.first()


class InMemoryDatabase:
    """One list of rows per table, in insertion order, and the schema's rules over them."""

    def __init__(
        self,
        *,
        tables: Sequence[Table] | None = None,
        checks: Mapping[str, tuple[str, Predicate]] = CHECKS,
        partial_indexes: Mapping[str, Predicate] = PARTIAL_INDEXES,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        if tables is None:
            mapped = OrmTables()
            tables = tuple(mapped.table(name) for name in sorted(OrmModels.orm_table_names()))
        self.tables: dict[str, Table] = {table.name: table for table in tables}
        self.rows: dict[str, Rows] = {name: [] for name in self.tables}
        self.now = now
        self._checks = checks
        self._partial = partial_indexes
        #: The database-side functions a statement may call. Advisory locks and `NOTIFY`
        #: have nothing to do here: one transaction runs at a time, and nothing listens.
        self.functions: Mapping[str, Callable[..., object]] = {
            "append_event": self.append_event,
            "hashtextextended": lambda text, seed: hash((text, seed)),
            "pg_advisory_xact_lock": lambda key: None,
            "pg_notify": lambda channel, payload: None,
        }

    def snapshot(self) -> dict[str, Rows]:
        return copy.deepcopy(self.rows)

    def restore(self, snapshot: dict[str, Rows]) -> None:
        self.rows = copy.deepcopy(snapshot)

    @staticmethod
    def violation(
        kind: type[asyncpg.IntegrityConstraintViolationError], constraint: str
    ) -> IntegrityError:
        """What SQLAlchemy raises over asyncpg: `orig.__cause__` is the driver's error."""
        driver = kind(f"violates constraint {constraint!r}")
        driver.constraint_name = constraint
        original = Exception(str(driver))
        original.__cause__ = driver
        original.sqlstate = driver.sqlstate  # type: ignore[attr-defined]
        return IntegrityError("in memory", {}, original)

    def stored(self, table: Table, values: Mapping[str, object]) -> dict[str, Any]:
        """The values as the column types would hold them."""
        row: dict[str, Any] = {}
        for name, value in values.items():
            column = table.c[name]
            if value is not None and isinstance(column.type, JSON):
                value = json.loads(json.dumps(value))
            elif value is not None and isinstance(column.type, Numeric) and column.type.scale:
                value = Decimal(str(value)).quantize(Decimal(1).scaleb(-column.type.scale))
            row[name] = value
        return row

    def complete(self, table: Table, values: Mapping[str, object]) -> dict[str, Any]:
        """A new row: what was given, then each column's default, then NULL."""
        given = dict(values)
        for column in table.columns:
            if column.name in given:
                continue
            if column.server_default is not None:
                given[column.name] = self._default(str(column.server_default.arg))  # type: ignore[attr-defined]
            elif column.default is not None and column.default.is_scalar:
                given[column.name] = column.default.arg  # type: ignore[attr-defined]
            else:
                given[column.name] = None
        return self.stored(table, given)

    def _default(self, sql: str) -> object:
        if sql == "now()":
            return self.now()
        if sql == "gen_random_uuid()":
            return uuid4()
        if sql in ("true", "false"):
            return sql == "true"
        if re.fullmatch(r"-?\d+", sql):
            return int(sql)
        if re.fullmatch(r"-?\d+\.\d+", sql):
            return float(sql)
        quoted = re.fullmatch(r"'(.*)'(::jsonb)?", sql)
        if quoted is None:
            raise NotImplementedError(f"InMemoryOrm does not interpret the default {sql!r}")
        return json.loads(quoted.group(1)) if quoted.group(2) else quoted.group(1)

    def keys_of(self, table: Table) -> Iterator[tuple[str, tuple[str, ...], Predicate | None]]:
        """Every unique key: the primary key, unique constraints and unique indexes."""
        primary = tuple(column.name for column in table.primary_key.columns)
        if primary:
            yield f"{table.name}_pkey", primary, None
        for constraint in table.constraints:
            if isinstance(constraint, UniqueConstraint):
                names = tuple(column.name for column in constraint.columns)
                yield str(constraint.name or f"{table.name}_{names[0]}_key"), names, None
        for index in table.indexes:
            if index.unique:
                names = tuple(column.name for column in index.columns)
                yield str(index.name), names, self._partial.get(str(index.name))

    def conflicting(
        self, table: Table, row: Mapping[str, Any], *, but: Mapping[str, Any] | None = None
    ) -> tuple[str, tuple[str, ...], dict[str, Any]] | None:
        for name, columns, where in self.keys_of(table):
            key = tuple(row[column] for column in columns)
            if None in key or (where is not None and not where(row)):
                continue
            for other in self.rows[table.name]:
                if other is but or (where is not None and not where(other)):
                    continue
                if tuple(other[column] for column in columns) == key:
                    return name, columns, other
        return None

    def verify(
        self, table: Table, row: Mapping[str, Any], *, replacing: dict[str, Any] | None = None
    ) -> None:
        """Raise what PostgreSQL would for this row."""
        for column in table.columns:
            if row[column.name] is None and not column.nullable:
                raise self.violation(asyncpg.NotNullViolationError, column.name)
        for name, (of_table, predicate) in self._checks.items():
            if of_table == table.name and not predicate(row):
                raise self.violation(asyncpg.CheckViolationError, name)
        for constraint in table.constraints:
            if isinstance(constraint, ForeignKeyConstraint):
                self._referenced(constraint, row)
        clash = self.conflicting(table, row, but=replacing)
        if clash is not None:
            raise self.violation(asyncpg.UniqueViolationError, clash[0])

    def _referenced(self, constraint: ForeignKeyConstraint, row: Mapping[str, Any]) -> None:
        wanted = {element.column.name: row[element.parent.name] for element in constraint.elements}
        parent = constraint.referred_table.name
        if None in wanted.values() or any(
            all(other[name] == value for name, value in wanted.items())
            for other in self.rows[parent]
        ):
            return
        raise self.violation(asyncpg.ForeignKeyViolationError, f"fkey_{parent}")

    def cascade(self, table: Table, gone: Mapping[str, Any]) -> None:
        for child in self.tables.values():
            for constraint in child.constraints:
                if not isinstance(constraint, ForeignKeyConstraint):
                    continue
                if constraint.referred_table.name != table.name:
                    continue
                pairs = [(e.parent.name, e.column.name) for e in constraint.elements]
                hit = [
                    row
                    for row in self.rows[child.name]
                    if all(row[mine] == gone[theirs] for mine, theirs in pairs)
                ]
                for row in hit:
                    if constraint.ondelete == "CASCADE":
                        self.rows[child.name].remove(row)
                        self.cascade(child, row)
                    elif constraint.ondelete == "SET NULL":
                        row.update({mine: None for mine, _ in pairs})
                    else:
                        raise self.violation(asyncpg.ForeignKeyViolationError, f"fkey_{table.name}")

    def append_event(self, *arguments: Any) -> int:
        """The `append_event()` SQL function (migrations 0002 and 0009): the next gapless
        per-project seq, and the event, in the caller's transaction."""
        names = (
            "project_id",
            "cycle",
            "phase",
            "kind",
            "engine_id",
            "job_id",
            "causation_id",
            "correlation_id",
            "provenance",
            "produced_at",
            "payload",
            "digest",
        )
        values = dict(zip(names, arguments, strict=True))
        counters = self.rows["event_seq"]
        counter = next((c for c in counters if c["project_id"] == values["project_id"]), None)
        if counter is None:
            counter = {"project_id": values["project_id"], "next_seq": 1}
            counters.append(counter)
        seq: int = counter["next_seq"]
        counter["next_seq"] = seq + 1
        table = self.tables["event"]
        row = self.complete(table, {**values, "seq": seq})
        self.verify(table, row)
        self.rows["event"].append(row)
        return seq


class InMemoryConnection:
    """One connection to the in-memory database. `now()` is the transaction's."""

    def __init__(self, database: InMemoryDatabase) -> None:
        self._database = database
        self.begin()

    def begin(self) -> None:
        self._started = self._database.now()
        self._snapshot = self._database.snapshot()
        self._dirty = False

    def in_transaction(self) -> bool:
        return self._dirty

    async def commit(self) -> None:
        self.begin()

    async def rollback(self) -> None:
        self._database.restore(self._snapshot)
        self.begin()

    async def get_raw_connection(self) -> object:
        raise NotImplementedError("InMemoryOrm does not interpret the driver connection")

    async def scalar(self, statement: object, parameters: object = None) -> Any:
        return (await self.execute(statement, parameters)).scalar()

    async def scalars(self, statement: object, parameters: object = None) -> MemoryMappings:
        return (await self.execute(statement, parameters)).scalars()

    async def execute(self, statement: object, parameters: object = None) -> MemoryResult:
        evaluator = SqlEvaluator(self._started, self._database.functions)
        # A statement is atomic on its own, so a refused row leaves none of it behind.
        before = self._database.snapshot()
        try:
            if isinstance(statement, Select):
                return self._select(statement, evaluator)
            if isinstance(statement, Insert):
                result = self._insert(statement, parameters, evaluator)
            elif isinstance(statement, Update):
                result = self._update(statement, evaluator)
            elif isinstance(statement, Delete):
                result = self._delete(statement, evaluator)
            else:
                raise evaluator.refuse(statement)
        except Exception:
            self._database.restore(before)
            raise
        self._dirty = True
        return result

    def _select(self, statement: Select[Any], evaluator: SqlEvaluator) -> MemoryResult:
        if statement._distinct or statement._having_criteria or statement._setup_joins:
            raise evaluator.refuse(statement)
        froms = statement.get_final_froms()
        if len(froms) > 1 or (froms and not isinstance(froms[0], Table)):
            raise evaluator.refuse(statement)
        source: Rows = self._database.rows[froms[0].name] if froms else [{}]  # type: ignore[attr-defined]
        matched = [row for row in source if evaluator.holds(statement.whereclause, row)]
        columns = list(statement.selected_columns)
        keys = [self._key(column) for column in columns]
        groups: list[tuple[dict[str, Any], Rows | None]]
        if statement._group_by_clauses:
            grouped: dict[tuple[Any, ...], Rows] = {}
            for row in matched:
                key = tuple(evaluator.value(by, row) for by in statement._group_by_clauses)
                grouped.setdefault(key, []).append(row)
            groups = [(rows[0], rows) for rows in grouped.values()]
        elif any(self._aggregates(column) for column in columns):
            groups = [(matched[0] if matched else {}, matched)]
        else:
            groups = [(row, None) for row in matched]
        for clause in reversed(statement._order_by_clauses):
            self._order(groups, clause, evaluator)
        offset = statement._offset_clause
        limit = statement._limit_clause
        if offset is not None:
            groups = groups[evaluator.value(offset, {}) :]
        if limit is not None:
            groups = groups[: evaluator.value(limit, {})]
        out = [
            tuple(copy.deepcopy(evaluator.value(c, row, group=group)) for c in columns)
            for row, group in groups
        ]
        # A SELECT makes nothing dirty; its rowcount is what it returned.
        return MemoryResult(keys, out, len(out))

    @staticmethod
    def _key(column: Any) -> str:
        """The name a row is read by; an unlabeled expression has none."""
        return str(getattr(column, "key", None) or getattr(column, "name", ""))

    @staticmethod
    def _aggregates(column: Any) -> bool:
        return any(
            isinstance(node, FunctionElement) and node.name.lower() in AGGREGATES
            for node in iterate(column)
        )

    @staticmethod
    def _order(
        groups: list[tuple[dict[str, Any], Rows | None]], clause: Any, evaluator: SqlEvaluator
    ) -> None:
        descending, nulls_first = False, None
        while isinstance(clause, UnaryExpression):
            if clause.modifier is operators.desc_op:
                descending = True
            elif clause.modifier is operators.nulls_first_op:
                nulls_first = True
            elif clause.modifier is operators.nulls_last_op:
                nulls_first = False
            elif clause.modifier is not operators.asc_op:
                raise evaluator.refuse(clause)
            clause = clause.element
        if nulls_first is None:
            nulls_first = descending

        def value(entry: tuple[dict[str, Any], Rows | None]) -> Any:
            return evaluator.value(clause, entry[0], group=entry[1])

        present = [entry for entry in groups if value(entry) is not None]
        absent = [entry for entry in groups if value(entry) is None]
        present.sort(key=value, reverse=descending)
        groups[:] = absent + present if nulls_first else present + absent

    def _returning(
        self, statement: Any, rows: Rows, evaluator: SqlEvaluator, rowcount: int
    ) -> MemoryResult:
        columns: list[Any] = []
        for item in statement._returning:
            columns.extend(item.columns if isinstance(item, Table) else [item])
        if not columns:
            return MemoryResult(rowcount=rowcount)
        return MemoryResult(
            [self._key(column) for column in columns],
            [tuple(copy.deepcopy(evaluator.value(c, row)) for c in columns) for row in rows],
            rowcount,
        )

    def _assigned(
        self,
        values: Mapping[Any, Any],
        row: Mapping[str, Any],
        evaluator: SqlEvaluator,
        excluded: Mapping[str, Any] | None = None,
    ) -> dict[str, Any]:
        out: dict[str, Any] = {}
        for column, expression in values.items():
            name = column if isinstance(column, str) else column.key
            if hasattr(expression, "__clause_element__"):
                expression = expression.__clause_element__()
            if isinstance(expression, Null):
                out[name] = None
            elif hasattr(expression, "_annotate"):
                out[name] = evaluator.value(expression, row, excluded=excluded)
            else:
                out[name] = expression
        return out

    def _insert(
        self, statement: Insert, parameters: object, evaluator: SqlEvaluator
    ) -> MemoryResult:
        if statement.select is not None:
            raise evaluator.refuse(statement)
        table: Table = statement.table  # type: ignore[assignment]
        if parameters is not None:
            given = [parameters] if isinstance(parameters, Mapping) else list(parameters)  # type: ignore[call-overload]
        elif statement._multi_values:
            given = [row for batch in statement._multi_values for row in batch]
        else:
            given = [{}]
        conflict = statement._post_values_clause  # type: ignore[attr-defined]
        written: Rows = []
        for one in given:
            values = self._assigned({**(statement._values or {}), **one}, {}, evaluator)
            row = self._database.complete(table, values)
            if conflict is not None:
                existing = self._clash(table, row, conflict, evaluator)
                if existing is not None:
                    if isinstance(conflict, OnConflictDoNothing):
                        continue
                    changes = self._assigned(
                        dict(conflict.update_values_to_set), existing, evaluator, excluded=row
                    )
                    merged = {**existing, **self._database.stored(table, changes)}
                    self._database.verify(table, merged, replacing=existing)
                    existing.update(merged)
                    written.append(existing)
                    continue
            self._database.verify(table, row)
            self._database.rows[table.name].append(row)
            written.append(row)
        return self._returning(statement, written, evaluator, len(written))

    def _clash(
        self, table: Table, row: dict[str, Any], conflict: Any, evaluator: SqlEvaluator
    ) -> dict[str, Any] | None:
        if not isinstance(conflict, OnConflictDoNothing | OnConflictDoUpdate):
            raise evaluator.refuse(conflict)
        target = conflict.inferred_target_elements
        if conflict.constraint_target is not None or conflict.inferred_target_whereclause:
            raise evaluator.refuse(conflict)
        if target is None:
            found = self._database.conflicting(table, row)
            return None if found is None else found[2]
        wanted = {element if isinstance(element, str) else element.key for element in target}
        for _, columns, where in self._database.keys_of(table):
            if set(columns) == wanted and where is None:
                return next(
                    (
                        other
                        for other in self._database.rows[table.name]
                        if all(other[c] == row[c] for c in columns)
                    ),
                    None,
                )
        raise evaluator.refuse(conflict)

    def _update(self, statement: Update, evaluator: SqlEvaluator) -> MemoryResult:
        table: Table = statement.table  # type: ignore[assignment]
        # The ledger is append-only, and no seam may rewrite it.
        if table.name == "event":
            raise evaluator.refuse(statement)
        matched = [
            row
            for row in self._database.rows[table.name]
            if evaluator.holds(statement.whereclause, row)
        ]
        for row in matched:
            changes = self._assigned(statement._values or {}, row, evaluator)
            merged = {**row, **self._database.stored(table, changes)}
            self._database.verify(table, merged, replacing=row)
            row.update(merged)
        return self._returning(statement, matched, evaluator, len(matched))

    def _delete(self, statement: Delete, evaluator: SqlEvaluator) -> MemoryResult:
        table: Table = statement.table  # type: ignore[assignment]
        if table.name == "event":
            raise evaluator.refuse(statement)
        rows = self._database.rows[table.name]
        matched = [row for row in rows if evaluator.holds(statement.whereclause, row)]
        for row in matched:
            rows.remove(row)
            self._database.cascade(table, row)
        return self._returning(statement, matched, evaluator, len(matched))


class InMemoryOrm:
    """`PostgresOrmInterface` over one `InMemoryDatabase`.

    One transaction at a time: a second task waits on the lock. The task that holds it may
    open another, which behaves as a SAVEPOINT.
    """

    def __init__(self, database: InMemoryDatabase | None = None) -> None:
        self.database = InMemoryDatabase() if database is None else database
        self.disposed = False
        self._lock = asyncio.Lock()
        self._holder: asyncio.Task[Any] | None = None
        self._engine = object()

    @property
    def engine(self) -> object:
        return self._engine

    @asynccontextmanager
    async def _held(self) -> AsyncIterator[InMemoryConnection]:
        task = asyncio.current_task()
        if task is not None and task is self._holder:
            yield InMemoryConnection(self.database)
            return
        async with self._lock:
            self._holder = task
            try:
                yield InMemoryConnection(self.database)
            finally:
                self._holder = None

    @asynccontextmanager
    async def connect(self) -> AsyncIterator[InMemoryConnection]:
        async with self._held() as conn:
            try:
                yield conn
            finally:
                # What is not committed is rolled back.
                await conn.rollback()

    @asynccontextmanager
    async def transaction(self) -> AsyncIterator[InMemoryConnection]:
        async with self._held() as conn:
            try:
                yield conn
            except BaseException:
                await conn.rollback()
                raise
            await conn.commit()

    @asynccontextmanager
    async def autocommit(self) -> AsyncIterator[InMemoryConnection]:
        async with self._held() as conn:
            yield conn

    @asynccontextmanager
    async def session(self) -> AsyncIterator[InMemoryConnection]:
        for _ in ():
            yield InMemoryConnection(self.database)
        raise NotImplementedError("InMemoryOrm does not interpret ORM sessions")

    async def dispose(self) -> None:
        self.disposed = True
