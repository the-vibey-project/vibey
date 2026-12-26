# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Persists every handoff attempt, including its violations, so gate
quality is queryable (data-model.md §3.7): "how often does claudeloop ->
codexloop need two attempts?" is a query, not a guess."""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import asdict
from uuid import UUID

from sqlalchemy import insert, select

from vibey.domain.engine.contracts.handoff_envelope import HandoffEnvelope
from vibey.domain.engine.models.gate_result import GateResult
from vibey.infrastructure.engine.repositories.handoff_row_mapper import HandoffRowMapper
from vibey.infrastructure.engine.repositories.interfaces.handoff_row_mapper_interface import (
    HandoffRowMapperInterface,
)
from vibey.infrastructure.engine.repositories.interfaces.postgres_handoff_repository_interface import (
    PostgresHandoffRepositoryInterface,
)
from vibey.infrastructure.engine.repositories.interfaces.postgres_orm_interface import (
    PostgresOrmInterface,
)
from vibey.infrastructure.engine.repositories.orm_tables import OrmTables


class PostgresHandoffRepository(PostgresHandoffRepositoryInterface):
    @staticmethod
    def _json_default(value: object) -> object:
        if isinstance(value, UUID):
            return str(value)
        if hasattr(value, "isoformat"):
            return value.isoformat()
        if hasattr(value, "value"):  # StrEnum / IntEnum members
            return value.value
        raise TypeError(f"not JSON serializable: {type(value).__name__}")

    @staticmethod
    def envelope_to_json(envelope: HandoffEnvelope) -> str:
        return json.dumps(
            asdict(envelope), default=PostgresHandoffRepository._json_default, sort_keys=True
        )

    @staticmethod
    def violations_to_json(result: GateResult) -> str:
        return json.dumps(
            [asdict(v) for v in result.violations],
            default=PostgresHandoffRepository._json_default,
            sort_keys=True,
        )

    def __init__(
        self, orm: PostgresOrmInterface, *, rows: HandoffRowMapperInterface | None = None
    ) -> None:
        self._orm = orm
        self._rows = HandoffRowMapper() if rows is None else rows
        self._handoffs = OrmTables().table("handoff")

    async def record(self, envelope: HandoffEnvelope) -> UUID:
        handoffs = self._handoffs
        statement = (
            insert(handoffs)
            .values(
                handoff_id=envelope.handoff_id,
                project_id=envelope.project_id,
                cycle=envelope.cycle,
                phase=envelope.phase.value,
                job_id=None,  # linked separately by the caller if applicable
                from_engine=(
                    envelope.from_engine.value if envelope.from_engine is not None else None
                ),
                to_engine=envelope.to_engine.value,
                reason=envelope.reason.value,
                from_seq=envelope.ledger_ref.from_seq,
                to_seq=envelope.ledger_ref.to_seq,
                range_digest=envelope.ledger_ref.digest,
                # Through the text form, which carries the serialization rules for
                # UUIDs, datetimes and enums; the column takes the plain value.
                envelope=json.loads(self.envelope_to_json(envelope)),
                gate_mode=envelope.gate.mode.value,
                gate_attempts=envelope.gate.attempts,
                gate_violations=json.loads(self.violations_to_json(envelope.gate)),
                accepted=envelope.gate.ok,
            )
            .returning(handoffs.c["handoff_id"])
        )
        async with self._orm.transaction() as conn:
            return UUID(str((await conn.execute(statement)).scalar_one()))

    async def get(self, handoff_id: UUID) -> Mapping[str, object] | None:
        statement = select(self._handoffs).where(self._handoffs.c["handoff_id"] == handoff_id)
        async with self._orm.connect() as conn:
            row = (await conn.execute(statement)).mappings().first()
        return None if row is None else self._rows.read(dict(row))

    async def list_for_pair(
        self, project_id: UUID, *, from_engine: str | None, to_engine: str
    ) -> tuple[Mapping[str, object], ...]:
        handoffs = self._handoffs
        statement = (
            select(handoffs)
            .where(
                handoffs.c["project_id"] == project_id,
                handoffs.c["to_engine"] == to_engine,
                handoffs.c["from_engine"].is_not_distinct_from(from_engine),
            )
            .order_by(handoffs.c["created_at"])
        )
        async with self._orm.connect() as conn:
            rows = (await conn.execute(statement)).mappings().all()
        return tuple(self._rows.read(dict(row)) for row in rows)
