# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from uuid import UUID

import asyncpg

from vibey.application.engine.contracts.engine_health_record import EngineHealthRecord
from vibey.domain.engine.services.circuit import Circuit
from vibey.domain.engine.services.engine import Engine
from vibey.infrastructure.engine.models.engine_health_row_mapper import (
    EngineHealthRowMapper,
)
from vibey.infrastructure.engine.repositories.engine_health_repository_support import (
    EngineHealthRepositorySupport,
)
from vibey.infrastructure.engine.repositories.interfaces.postgres_engine_health_repository_interface import (
    PostgresEngineHealthRepositoryInterface,
)


class PostgresEngineHealthRepository(PostgresEngineHealthRepositoryInterface):
    def __init__(self, pool: asyncpg.Pool, *, rows: EngineHealthRowMapper | None = None) -> None:
        if rows is None:
            rows = EngineHealthRepositorySupport.health_rows()
        self._pool = pool
        self._rows = rows

    async def get(self, project_id: UUID, engine_id: str) -> EngineHealthRecord | None:
        async with self._pool.acquire() as conn:
            row = await conn.fetchrow(
                "SELECT * FROM engine_health WHERE project_id = $1 AND engine_id = $2",
                project_id,
                engine_id,
            )
            return self._rows.to_record(row) if row is not None else None

    async def upsert(self, record: EngineHealthRecord) -> EngineHealthRecord:
        if Circuit.CIRCUIT_STATE_PARSER.known(str(record.circuit)) is None:
            raise ValueError(f"refusing to write unknown circuit {record.circuit!s}")
        engine_id = Engine.engine_id_parser().known(str(record.engine_id))
        if engine_id is None:
            # Writers stay strict (vibey#287): this vibey reads a newer engine's
            # health row but never writes one -- it cannot run that engine, so it
            # has nothing true to say about its health.
            raw = getattr(record.engine_id, "value", str(record.engine_id))
            raise ValueError(
                f"refusing to write health for engine {raw!r}, which this vibey does not know"
            )
        async with self._pool.acquire() as conn:
            row = await conn.fetchrow(
                """
                INSERT INTO engine_health (
                    project_id, engine_id, installed, version, conformance_ok,
                    conformance_at, auth_ok_at, circuit, capacity_state, resets_at,
                    probe_next_at, probe_attempt, consecutive_fail, ewma_failure,
                    cost_usd_cycle, selected_count
                ) VALUES (
                    $1, $2, $3, $4, $5, $6, $7, $8::circuit_state, $9, $10,
                    $11, $12, $13, $14, $15, $16
                )
                ON CONFLICT (project_id, engine_id) DO UPDATE SET
                    installed        = EXCLUDED.installed,
                    version          = EXCLUDED.version,
                    conformance_ok   = EXCLUDED.conformance_ok,
                    conformance_at   = EXCLUDED.conformance_at,
                    auth_ok_at       = EXCLUDED.auth_ok_at,
                    circuit          = EXCLUDED.circuit,
                    capacity_state   = EXCLUDED.capacity_state,
                    resets_at        = EXCLUDED.resets_at,
                    probe_next_at    = EXCLUDED.probe_next_at,
                    probe_attempt    = EXCLUDED.probe_attempt,
                    consecutive_fail = EXCLUDED.consecutive_fail,
                    ewma_failure     = EXCLUDED.ewma_failure,
                    cost_usd_cycle   = EXCLUDED.cost_usd_cycle,
                    selected_count   = EXCLUDED.selected_count
                RETURNING *
                """,
                record.project_id,
                engine_id.value,
                record.installed,
                record.version,
                record.conformance_ok,
                record.conformance_at,
                record.auth_ok_at,
                record.circuit,
                record.capacity_state,
                record.resets_at,
                record.probe_next_at,
                record.probe_attempt,
                record.consecutive_fail,
                record.ewma_failure,
                record.cost_usd_cycle,
                record.selected_count,
            )
            if row is None:
                raise LookupError(f"upsert: no row returned for engine_health {record.engine_id}")
            return self._rows.to_record(row)

    async def list_for_project(self, project_id: UUID) -> tuple[EngineHealthRecord, ...]:
        async with self._pool.acquire() as conn:
            rows = await conn.fetch(
                "SELECT * FROM engine_health WHERE project_id = $1 ORDER BY engine_id",
                project_id,
            )
            return tuple(self._rows.to_record(r) for r in rows)
