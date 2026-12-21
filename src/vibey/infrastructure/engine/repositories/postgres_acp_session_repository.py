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

import json
from collections.abc import Mapping
from datetime import datetime
from typing import Any, Final

import asyncpg

from vibey.application.engine.contracts.session_event import SessionEvent
from vibey.application.engine.contracts.session_record import SessionRecord
from vibey.application.engine.contracts.session_summary import SessionSummary
from vibey.domain.engine.models.acp_session_limit_reached import AcpSessionLimitReached
from vibey.domain.engine.models.session_event_conflict import SessionEventConflict
from vibey.infrastructure.engine.repositories.interfaces.postgres_acp_session_repository_interface import (
    PostgresAcpSessionRepositoryInterface,
)


class PostgresAcpSessionRepository(PostgresAcpSessionRepositoryInterface):
    """Declared by `application/acp/interfaces/acp_session_repository_interface.py`."""

    _CREATE: Final = """
INSERT INTO acp_session (session_id, cwd, created_by)
SELECT $1, $2, $3
WHERE (SELECT count(*) FROM acp_session WHERE created_by = $3) < $4
ON CONFLICT (session_id) DO NOTHING
RETURNING 1
"""

    _APPEND: Final = """
WITH inserted AS (
    INSERT INTO acp_session_event (session_id, seq, kind, payload)
    SELECT $1::text, $2::bigint, $3::text, $4::jsonb
    WHERE $2::bigint <= $5::bigint
    ON CONFLICT (session_id, seq) DO NOTHING
    RETURNING 1
)
SELECT EXISTS (SELECT 1 FROM inserted) AS inserted,
       EXISTS (
           SELECT 1 FROM acp_session_event
           WHERE session_id = $1 AND seq = $2 AND kind = $3 AND payload = $4::jsonb
       ) AS same
"""

    _SAME: Final = """
SELECT kind = $3 AND payload = $4::jsonb AS same FROM acp_session_event
WHERE session_id = $1 AND seq = $2
"""

    _EVENTS: Final = """
SELECT seq, kind, payload FROM acp_session_event
WHERE session_id = $1 AND seq > $2
ORDER BY seq
LIMIT $3
"""

    _LIST: Final = """
WITH listed AS (
    SELECT s.session_id, s.cwd,
           COALESCE(newest.recorded_at, s.created_at) AS updated_at,
           (SELECT e.payload->>'title' FROM acp_session_event e
            WHERE e.session_id = s.session_id AND e.kind = 'title'
            ORDER BY e.seq DESC LIMIT 1) AS title,
           COALESCE(newest.kind = 'closed', false) AS closed
    FROM acp_session s
    LEFT JOIN LATERAL (
        SELECT e.recorded_at, e.kind FROM acp_session_event e
        WHERE e.session_id = s.session_id
        ORDER BY e.seq DESC LIMIT 1
    ) newest ON true
    WHERE s.created_by = $1 AND ($2::text IS NULL OR s.cwd = $2)
)
SELECT session_id, cwd, updated_at, title, closed FROM listed
WHERE $3::timestamptz IS NULL OR (updated_at, session_id) < ($3::timestamptz, $4::text)
ORDER BY updated_at DESC, session_id DESC
LIMIT $5
"""

    _OWNER: Final = "SELECT created_by, cwd FROM acp_session WHERE session_id = $1"

    _SUMMARY: Final = """
SELECT
    (SELECT e.seq FROM acp_session_event e WHERE e.session_id = $1
     ORDER BY e.seq DESC LIMIT 1) AS newest_seq,
    (SELECT e.payload FROM acp_session_event e WHERE e.session_id = $1 AND e.kind = 'mode'
     ORDER BY e.seq DESC LIMIT 1) AS mode,
    (SELECT e.payload FROM acp_session_event e WHERE e.session_id = $1 AND e.kind = 'attach'
     ORDER BY e.seq DESC LIMIT 1) AS attach,
    (SELECT e.payload FROM acp_session_event e WHERE e.session_id = $1 AND e.kind = 'title'
     ORDER BY e.seq DESC LIMIT 1) AS title
"""

    def __init__(self, pool: asyncpg.Pool) -> None:
        self._pool = pool

    async def create(self, session_id: str, cwd: str, created_by: str, *, limit: int) -> bool:
        async with self._pool.acquire() as conn:
            return (
                await conn.fetchval(
                    PostgresAcpSessionRepository._CREATE, session_id, cwd, created_by, limit
                )
                is not None
            )

    async def append(
        self, session_id: str, seq: int, kind: str, payload: Mapping[str, Any], *, limit: int
    ) -> bool:
        document = json.dumps(dict(payload))
        async with self._pool.acquire() as conn:
            row = await conn.fetchrow(
                PostgresAcpSessionRepository._APPEND, session_id, seq, kind, document, limit
            )
            if row is not None and (row["inserted"] or row["same"]):
                return True
            held = await conn.fetchrow(
                PostgresAcpSessionRepository._SAME, session_id, seq, kind, document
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
        async with self._pool.acquire() as conn:
            rows = await conn.fetch(PostgresAcpSessionRepository._EVENTS, session_id, after, limit)
        return tuple(
            SessionEvent(seq=row["seq"], kind=row["kind"], payload=json.loads(row["payload"]))
            for row in rows
        )

    async def list(
        self,
        created_by: str,
        *,
        cwd: str | None,
        cursor: tuple[datetime, str] | None,
        limit: int,
    ) -> tuple[SessionRecord, ...]:
        stamp, after = cursor if cursor is not None else (None, None)
        async with self._pool.acquire() as conn:
            rows = await conn.fetch(
                PostgresAcpSessionRepository._LIST, created_by, cwd, stamp, after, limit
            )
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
        async with self._pool.acquire() as conn:
            row = await conn.fetchrow(PostgresAcpSessionRepository._OWNER, session_id)
        return (row["created_by"], row["cwd"]) if row is not None else None

    async def summary(self, session_id: str) -> SessionSummary:
        async with self._pool.acquire() as conn:
            # A SELECT of scalar subqueries returns exactly one row.
            (row,) = await conn.fetch(PostgresAcpSessionRepository._SUMMARY, session_id)
        mode, attach, title = (
            json.loads(row[column]) if row[column] is not None else None
            for column in ("mode", "attach", "title")
        )
        return SessionSummary(
            newest_seq=row["newest_seq"] or 0, mode=mode, attach=attach, title=title
        )
