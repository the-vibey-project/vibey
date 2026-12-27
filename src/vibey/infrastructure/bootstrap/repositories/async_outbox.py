# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The transactional outbox on an async SQLAlchemy connection, as Core statements."""

import json
from collections.abc import Mapping
from datetime import timedelta
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import Interval, case, func, literal, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncConnection

from vibey.infrastructure.bootstrap.contracts.outbox_message import OutboxMessage
from vibey.infrastructure.bootstrap.repositories.interfaces.async_outbox_interface import (
    AsyncOutboxInterface,
)
from vibey.infrastructure.bootstrap.repositories.outbox import Outbox
from vibey.infrastructure.bootstrap.repositories.outbox_table import OutboxTable
from vibey.infrastructure.bootstrap.services.counters import Counters


class AsyncOutbox(AsyncOutboxInterface):
    """An outbox on the caller's connection, so `enqueue` commits with the caller's work.

    Claiming needs no open transaction around the send: give it a connection in
    autocommit isolation. On any other connection a claim is uncommitted until the
    caller commits, and a crash then returns the rows to pending.

    Delivery is at least once. With `track_claims`, `reclaim_stale` returns the rows a
    dead sender left claimed, so consumers de-duplicate on the idempotency key.

    Unlike `Outbox.enqueue`, `enqueue` counts only the messages it inserted.
    """

    def __init__(
        self, conn: AsyncConnection, *, table: str = "outbox", track_claims: bool = False
    ) -> None:
        self._conn = conn
        self._tracked = track_claims
        self._table = OutboxTable().build(table, tracked=track_claims)

    async def enqueue(self, idempotency_key: str, payload: Mapping[str, object]) -> bool:
        statement = (
            insert(self._table)
            .values(id=uuid4(), idempotency_key=idempotency_key, payload=dict(payload))
            .on_conflict_do_nothing(index_elements=[self._table.c.idempotency_key])
        )
        inserted = (await self._conn.execute(statement)).rowcount == 1
        if inserted:
            Counters.bump_counter("outbox.enqueued")
        return inserted

    async def claim_batch(self, limit: int, *, max_attempts: int = 5) -> list[OutboxMessage]:
        table = self._table
        # A CTE, so the locking subquery runs once and `limit` holds whatever the plan.
        claim = (
            select(table.c.id)
            .where(
                table.c.status == Outbox.STATUS_PENDING,
                table.c.attempt_count < max_attempts,
            )
            .order_by(table.c.created_at)
            .limit(limit)
            .with_for_update(skip_locked=True)
            .cte("claim")
            .prefix_with("MATERIALIZED")
        )
        values: dict[str, Any] = {"status": Outbox.STATUS_SENDING}
        if self._tracked:
            values["claimed_at"] = func.now()
        statement = (
            update(table).where(table.c.id.in_(select(claim.c.id))).values(values).returning(table)
        )
        rows = (await self._conn.execute(statement)).mappings().all()
        if rows:
            Counters.bump_counter("outbox.claimed", len(rows))
        # RETURNING promises no order.
        return [self._message(row) for row in sorted(rows, key=lambda row: row["created_at"])]

    async def mark_sent(self, msg_id: str) -> None:
        await self._conn.execute(
            update(self._table)
            .where(self._table.c.id == UUID(msg_id))
            .values(status=Outbox.STATUS_SENT, sent_at=func.now())
        )
        Counters.bump_counter("outbox.sent")

    async def mark_failed(self, msg_id: str, error: str, *, max_attempts: int = 5) -> None:
        table = self._table
        values: dict[str, Any] = {
            "attempt_count": table.c.attempt_count + 1,
            "last_error": error[:2000],
            "status": case(
                (table.c.attempt_count + 1 >= max_attempts, Outbox.STATUS_FAILED),
                else_=Outbox.STATUS_PENDING,
            ),
        }
        if self._tracked:
            values["claimed_at"] = None
        await self._conn.execute(update(table).where(table.c.id == UUID(msg_id)).values(values))
        Counters.bump_counter("outbox.failed")

    async def reclaim_stale(self, older_than: timedelta) -> int:
        if not self._tracked:
            raise ValueError("reclaim_stale needs track_claims: untracked rows have no claimed_at")
        table = self._table
        statement = (
            update(table)
            .where(
                table.c.status == Outbox.STATUS_SENDING,
                table.c.claimed_at < func.now() - literal(older_than, Interval()),
            )
            .values(status=Outbox.STATUS_PENDING, claimed_at=None)
        )
        reclaimed = int((await self._conn.execute(statement)).rowcount)
        if reclaimed:
            Counters.bump_counter("outbox.reclaimed", reclaimed)
        return reclaimed

    def _message(self, row: Any) -> OutboxMessage:
        # A driver that hands jsonb back undecoded, as the sync drainer also allows for.
        payload = row["payload"]
        return OutboxMessage(
            id=str(row["id"]),
            idempotency_key=row["idempotency_key"],
            payload=json.loads(payload) if isinstance(payload, str) else payload,
            status=row["status"],
            attempt_count=row["attempt_count"],
            last_error=row["last_error"],
            created_at=row["created_at"],
            sent_at=row["sent_at"],
        )
