# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import json
from typing import Any, cast

import asyncpg
from sqlalchemy import func, literal, select
from sqlalchemy.ext.asyncio import AsyncConnection

from vibey.domain.engine.models.ledger_event import LedgerEvent
from vibey.domain.engine.services.ledger import Ledger
from vibey.infrastructure.engine.models.ledger_event_draft import LedgerEventDraft
from vibey.infrastructure.engine.repositories.interfaces.connection_event_appender_interface import (
    ConnectionEventAppenderInterface,
)
from vibey.infrastructure.engine.repositories.orm_tables import OrmTables
from vibey.infrastructure.engine.services.credential_redactor import CredentialRedactor
from vibey.infrastructure.engine.services.jsonb_payload import JsonbPayload


class ConnectionEventAppender(ConnectionEventAppenderInterface):
    """One append on a connection the caller owns.

    Split out of `PostgresLedgerRepository` so a write that must be atomic
    with something else -- a phase compare-and-set, say -- can put the event
    and that other write in the SAME transaction. Appending after the other
    statement's transaction committed would lose the event outright whenever
    the worker dies in between, and the ledger is append-only: there is no
    later correction that can put a missing event back where it belonged.
    """

    async def append(
        self,
        conn: asyncpg.pool.PoolConnectionProxy | asyncpg.Connection | AsyncConnection,
        draft: LedgerEventDraft,
    ) -> LedgerEvent:
        # Redaction happens here, immediately before the payload is
        # persisted, and the digest is recomputed over what actually lands
        # in the column -- never over the pre-redaction payload the caller
        # built the draft from. A digest over unredacted content would be
        # useless for R6 range integrity once the stored payload differs.
        # "What lands" is jsonb's rendering, not Python's: jsonb rewrites some
        # numbers (vibey#1883), so both the digest and the stored text are taken
        # from the form it will hand back.
        from vibey.infrastructure.engine.repositories.ledger_repository import LedgerRepository

        redacted_payload = JsonbPayload.stored_form(
            CredentialRedactor.redact_payload(draft.payload)
        )
        digest = Ledger.digest_event(redacted_payload)

        if not hasattr(conn, "fetchval"):
            seam = cast(AsyncConnection, conn)
            return await self._append_through_orm(seam, draft, redacted_payload, digest)

        # legacy asyncpg path: removed once every writer's transaction is on the ORM seam
        legacy = cast("asyncpg.Connection", conn)
        seq = await legacy.fetchval(
            """
            SELECT append_event(
                $1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11::jsonb, $12
            )
            """,
            draft.project_id,
            draft.cycle,
            draft.phase.value,
            draft.kind.value,
            draft.engine_id.value if draft.engine_id is not None else None,
            draft.job_id,
            draft.causation_id,
            draft.correlation_id,
            draft.provenance.value,
            draft.produced_at,
            json.dumps(redacted_payload),
            digest,
        )
        row = await legacy.fetchrow(
            "SELECT * FROM event WHERE project_id = $1 AND seq = $2",
            draft.project_id,
            seq,
        )
        if row is None:
            raise LookupError(f"append_event returned seq {seq} but no row exists")
        return LedgerRepository.event_rows().to_event(row)

    async def _append_through_orm(
        self,
        conn: AsyncConnection,
        draft: LedgerEventDraft,
        payload: dict[str, Any],
        digest: str,
    ) -> LedgerEvent:
        from vibey.infrastructure.engine.repositories.ledger_repository import LedgerRepository

        event = OrmTables().table("event")
        columns: tuple[tuple[str, object], ...] = (
            ("project_id", draft.project_id),
            ("cycle", draft.cycle),
            ("phase", draft.phase.value),
            ("kind", draft.kind.value),
            ("engine_id", draft.engine_id.value if draft.engine_id is not None else None),
            ("job_id", draft.job_id),
            ("causation_id", draft.causation_id),
            ("correlation_id", draft.correlation_id),
            ("provenance", draft.provenance.value),
            ("produced_at", draft.produced_at),
            ("payload", payload),
            ("digest", digest),
        )
        # Each argument is typed from its column: an untyped str binds as VARCHAR, which
        # PostgreSQL will not cast to the `phase` or `provenance` enum.
        arguments = (literal(value, event.c[name].type) for name, value in columns)
        seq = await conn.scalar(select(func.append_event(*arguments)))
        statement = select(event).where(
            event.c["project_id"] == draft.project_id, event.c["seq"] == seq
        )
        row = (await conn.execute(statement)).mappings().first()
        if row is None:
            raise LookupError(f"append_event returned seq {seq} but no row exists")
        return LedgerRepository.event_rows().to_event(dict(row))
