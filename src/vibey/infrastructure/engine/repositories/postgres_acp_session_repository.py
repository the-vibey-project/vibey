# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""ACP sessions and their logs in PostgreSQL (SP-ACP, migration 0023).

Both tables are append-only by trigger, and the application role holds only `SELECT` and
`INSERT` on them (`ledger_guard.APP_ROLE_GRANTS`): everything this needs. An append is one
statement that inserts, or -- when the `(session_id, seq)` is taken -- reports whether the row
there is the same event, so a resend is answered as stored and a different event at that `seq`
is a `SessionEventConflict`, never an overwrite.

A list is a keyset over `(updated_at, session_id)` descending, where `updated_at` is the newest
event's `recorded_at` (the session's `created_at` before any). A row tuple comparison against
the cursor, never a time comparison alone, so sessions sharing one instant neither repeat nor
fall between pages.

Declared by `application/acp/interfaces/acp_session_repository_interface.py`.
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime
from typing import Any

from sqlalchemy import Select, exists, false, func, literal, select, true, tuple_
from sqlalchemy.dialects.postgresql import insert

from vibey.application.engine.contracts.session_event import SessionEvent
from vibey.application.engine.contracts.session_record import SessionRecord
from vibey.application.engine.contracts.session_summary import SessionSummary
from vibey.domain.engine.models.acp_session_limit_reached import AcpSessionLimitReached
from vibey.domain.engine.models.session_event_conflict import SessionEventConflict
from vibey.infrastructure.engine.repositories.interfaces.postgres_acp_session_repository_interface import (
    PostgresAcpSessionRepositoryInterface,
)
from vibey.infrastructure.engine.repositories.interfaces.postgres_orm_interface import (
    PostgresOrmInterface,
)
from vibey.infrastructure.engine.repositories.orm_tables import OrmTables


class PostgresAcpSessionRepository(PostgresAcpSessionRepositoryInterface):
    """Declared by `application/acp/interfaces/acp_session_repository_interface.py`."""

    def __init__(self, orm: PostgresOrmInterface) -> None:
        self._orm = orm
        tables = OrmTables()
        self._sessions = tables.table("acp_session")
        self._events = tables.table("acp_session_event")

    async def create(self, session_id: str, cwd: str, created_by: str, *, limit: int) -> bool:
        sessions = self._sessions
        held = (
            select(func.count())
            .select_from(sessions)
            .where(sessions.c["created_by"] == created_by)
            .scalar_subquery()
        )
        statement = (
            insert(sessions)
            .from_select(
                ["session_id", "cwd", "created_by"],
                select(literal(session_id), literal(cwd), literal(created_by)).where(held < limit),
            )
            .on_conflict_do_nothing(index_elements=[sessions.c["session_id"]])
            .returning(sessions.c["session_id"])
        )
        async with self._orm.autocommit() as conn:
            return await conn.scalar(statement) is not None

    async def append(
        self, session_id: str, seq: int, kind: str, payload: Mapping[str, Any], *, limit: int
    ) -> bool:
        events = self._events
        document = dict(payload)
        at_seq = (events.c["session_id"] == session_id, events.c["seq"] == seq)
        same = (events.c["kind"] == kind) & (events.c["payload"] == document)
        inserted = (
            insert(events)
            .from_select(
                ["session_id", "seq", "kind", "payload"],
                select(
                    literal(session_id),
                    literal(seq, events.c["seq"].type),
                    literal(kind),
                    literal(document, events.c["payload"].type),
                ).where(literal(seq, events.c["seq"].type) <= limit),
            )
            .on_conflict_do_nothing(index_elements=[events.c["session_id"], events.c["seq"]])
            .returning(events.c["seq"])
            .cte("inserted")
        )
        statement = select(
            exists(select(inserted.c["seq"])).label("inserted"),
            exists(select(events.c["seq"]).where(*at_seq, same)).label("same"),
        )
        async with self._orm.autocommit() as conn:
            row = (await conn.execute(statement)).mappings().first()
            if row is not None and (row["inserted"] or row["same"]):
                return True
            held = (
                (await conn.execute(select(same.label("same")).where(*at_seq))).mappings().first()
            )
        if held is None:
            raise AcpSessionLimitReached(
                f"session {session_id} holds the most events the hub keeps for one session "
                f"({limit}, [acp] session_events_max); nothing kept was changed"
            )
        if not held["same"]:
            raise SessionEventConflict(
                f"session {session_id} already holds another event at seq {seq}"
            )
        return True

    async def events_after(
        self, session_id: str, after: int, limit: int
    ) -> tuple[SessionEvent, ...]:
        events = self._events
        statement = (
            select(events.c["seq"], events.c["kind"], events.c["payload"])
            .where(events.c["session_id"] == session_id, events.c["seq"] > after)
            .order_by(events.c["seq"])
            .limit(limit)
        )
        async with self._orm.autocommit() as conn:
            rows = (await conn.execute(statement)).mappings().all()
        return tuple(
            SessionEvent(seq=row["seq"], kind=row["kind"], payload=row["payload"]) for row in rows
        )

    async def list(
        self,
        created_by: str,
        *,
        cwd: str | None,
        cursor: tuple[datetime, str] | None,
        limit: int,
    ) -> tuple[SessionRecord, ...]:
        sessions = self._sessions
        events = self._events
        newest = (
            select(events.c["recorded_at"], events.c["kind"])
            .where(events.c["session_id"] == sessions.c["session_id"])
            .order_by(events.c["seq"].desc())
            .limit(1)
            .lateral("newest")
        )
        title = (
            select(events.c["payload"]["title"].astext)
            .where(events.c["session_id"] == sessions.c["session_id"], events.c["kind"] == "title")
            .order_by(events.c["seq"].desc())
            .limit(1)
            .scalar_subquery()
        )
        owned = (
            select(
                sessions.c["session_id"],
                sessions.c["cwd"],
                func.coalesce(newest.c["recorded_at"], sessions.c["created_at"]).label(
                    "updated_at"
                ),
                title.label("title"),
                func.coalesce(newest.c["kind"] == "closed", false()).label("closed"),
            )
            .select_from(sessions.outerjoin(newest, true()))
            .where(sessions.c["created_by"] == created_by)
        )
        if cwd is not None:
            owned = owned.where(sessions.c["cwd"] == cwd)
        listed = owned.cte("listed")
        statement = select(listed)
        if cursor is not None:
            statement = statement.where(
                tuple_(listed.c["updated_at"], listed.c["session_id"])
                < tuple_(literal(cursor[0]), literal(cursor[1]))
            )
        statement = statement.order_by(
            listed.c["updated_at"].desc(), listed.c["session_id"].desc()
        ).limit(limit)
        async with self._orm.autocommit() as conn:
            rows = (await conn.execute(statement)).mappings().all()
        return tuple(
            SessionRecord(
                session_id=row["session_id"],
                cwd=row["cwd"],
                title=row["title"],
                updated_at=row["updated_at"],
                closed=row["closed"],
            )
            for row in rows
        )

    async def owner(self, session_id: str) -> tuple[str, str] | None:
        sessions = self._sessions
        statement = select(sessions.c["created_by"], sessions.c["cwd"]).where(
            sessions.c["session_id"] == session_id
        )
        async with self._orm.autocommit() as conn:
            row = (await conn.execute(statement)).mappings().first()
        return (row["created_by"], row["cwd"]) if row is not None else None

    async def summary(self, session_id: str) -> SessionSummary:
        events = self._events

        def newest(column: str, kind: str | None) -> Select[Any]:
            found = select(events.c[column]).where(events.c["session_id"] == session_id)
            if kind is not None:
                found = found.where(events.c["kind"] == kind)
            return found.order_by(events.c["seq"].desc()).limit(1)

        statement = select(
            newest("seq", None).scalar_subquery().label("newest_seq"),
            *(
                newest("payload", kind).scalar_subquery().label(kind)
                for kind in ("mode", "attach", "title")
            ),
        )
        async with self._orm.autocommit() as conn:
            # A SELECT of scalar subqueries returns exactly one row.
            (row,) = (await conn.execute(statement)).mappings().all()
        return SessionSummary(
            newest_seq=row["newest_seq"] or 0,
            mode=row["mode"],
            attach=row["attach"],
            title=row["title"],
        )
