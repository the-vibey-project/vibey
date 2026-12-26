# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from typing import Final
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert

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
from vibey.infrastructure.engine.repositories.interfaces.postgres_orm_interface import (
    PostgresOrmInterface,
)
from vibey.infrastructure.engine.repositories.orm_tables import OrmTables


class PostgresEngineHealthRepository(PostgresEngineHealthRepositoryInterface):
    _UPSERTED: Final = (
        "installed",
        "version",
        "conformance_ok",
        "conformance_at",
        "auth_ok_at",
        "circuit",
        "capacity_state",
        "resets_at",
        "probe_next_at",
        "probe_attempt",
        "consecutive_fail",
        "ewma_failure",
        "cost_usd_cycle",
        "selected_count",
    )

    def __init__(
        self, orm: PostgresOrmInterface, *, rows: EngineHealthRowMapper | None = None
    ) -> None:
        if rows is None:
            rows = EngineHealthRepositorySupport.health_rows()
        self._orm = orm
        self._rows = rows
        self._health = OrmTables().table("engine_health")

    async def get(self, project_id: UUID, engine_id: str) -> EngineHealthRecord | None:
        health = self._health
        statement = select(health).where(
            health.c["project_id"] == project_id, health.c["engine_id"] == engine_id
        )
        async with self._orm.connect() as conn:
            row = (await conn.execute(statement)).mappings().first()
        return None if row is None else self._rows.to_record(dict(row))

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
        health = self._health
        insert = pg_insert(health).values(
            project_id=record.project_id,
            engine_id=engine_id.value,
            installed=record.installed,
            version=record.version,
            conformance_ok=record.conformance_ok,
            conformance_at=record.conformance_at,
            auth_ok_at=record.auth_ok_at,
            circuit=str(record.circuit),
            capacity_state=record.capacity_state,
            resets_at=record.resets_at,
            probe_next_at=record.probe_next_at,
            probe_attempt=record.probe_attempt,
            consecutive_fail=record.consecutive_fail,
            ewma_failure=record.ewma_failure,
            cost_usd_cycle=record.cost_usd_cycle,
            selected_count=record.selected_count,
        )
        statement = insert.on_conflict_do_update(
            index_elements=[health.c["project_id"], health.c["engine_id"]],
            set_={name: insert.excluded[name] for name in self._UPSERTED},
        ).returning(*health.c)
        async with self._orm.transaction() as conn:
            row = (await conn.execute(statement)).mappings().first()
        if row is None:
            raise LookupError(f"upsert: no row returned for engine_health {record.engine_id}")
        return self._rows.to_record(dict(row))

    async def list_for_project(self, project_id: UUID) -> tuple[EngineHealthRecord, ...]:
        health = self._health
        statement = (
            select(health)
            .where(health.c["project_id"] == project_id)
            .order_by(health.c["engine_id"])
        )
        async with self._orm.connect() as conn:
            rows = (await conn.execute(statement)).mappings().all()
        return tuple(self._rows.to_record(dict(row)) for row in rows)
