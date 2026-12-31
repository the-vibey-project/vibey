# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
import json
from datetime import UTC, datetime, timedelta
from uuid import UUID

import asyncpg
import pytest
from sqlalchemy.exc import IntegrityError

from tests.fakes.orm import FakeOrm, FakeResult
from vibey.application.engine.contracts.engine_health_record import EngineHealthRecord
from vibey.application.engine.contracts.rotation_cursor import RotationCursor
from vibey.domain.engine.models.backoff_probe import BackoffProbe
from vibey.domain.engine.models.credits_exhausted import CreditsExhausted
from vibey.domain.engine.models.deadline_probe import DeadlineProbe
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.window_exhausted import WindowExhausted
from vibey.domain.engine.services.circuit import Circuit
from vibey.infrastructure.engine.repositories.interfaces.postgres_orm_interface import (
    PostgresOrmInterface,
)
from vibey.infrastructure.engine.repositories.postgres_engine_health_repository import (
    PostgresEngineHealthRepository,
)
from vibey.infrastructure.engine.repositories.postgres_rotation_cursor_repository import (
    PostgresRotationCursorRepository,
)

NOW = datetime(2026, 1, 1, tzinfo=UTC)


def _record(
    project_id: UUID, engine_id: str = "claudeloop", **overrides: object
) -> EngineHealthRecord:
    defaults: dict[str, object] = {
        "project_id": project_id,
        "engine_id": EngineId(engine_id),
        "installed": True,
        "version": "1.2.3",
        "conformance_ok": True,
        "conformance_at": NOW,
        "auth_ok_at": NOW,
        "circuit": "closed",
        "capacity_state": None,
        "resets_at": None,
        "probe_next_at": None,
        "probe_attempt": 0,
        "consecutive_fail": 0,
        "ewma_failure": 0.0,
        "cost_usd_cycle": 0.0,
        "selected_count": 0,
    }
    defaults.update(overrides)
    return EngineHealthRecord(**defaults)  # type: ignore[arg-type]


async def test_upsert_then_get_round_trips(orm: PostgresOrmInterface, orm_project_id: UUID) -> None:
    repo = PostgresEngineHealthRepository(orm)

    written = await repo.upsert(_record(orm_project_id))
    fetched = await repo.get(orm_project_id, "claudeloop")

    assert fetched is not None
    assert fetched.engine_id == "claudeloop"
    assert fetched.circuit == "closed"
    assert written.project_id == orm_project_id


async def test_upsert_is_idempotent_on_project_and_engine(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    repo = PostgresEngineHealthRepository(migrated_pool)

    await repo.upsert(_record(project_id, selected_count=1))
    await repo.upsert(_record(project_id, selected_count=2))

    async with migrated_pool.acquire() as conn:
        count = await conn.fetchval(
            "SELECT count(*) FROM engine_health WHERE project_id = $1 AND engine_id = 'claudeloop'",
            project_id,
        )
    assert count == 1

    fetched = await repo.get(project_id, "claudeloop")
    assert fetched is not None
    assert fetched.selected_count == 2


async def test_list_for_project_returns_all_engines_ordered(
    orm: PostgresOrmInterface, orm_project_id: UUID
) -> None:
    repo = PostgresEngineHealthRepository(orm)
    await repo.upsert(_record(orm_project_id, engine_id="codexloop"))
    await repo.upsert(_record(orm_project_id, engine_id="claudeloop"))

    records = await repo.list_for_project(orm_project_id)

    assert [r.engine_id for r in records] == ["claudeloop", "codexloop"]


async def test_get_returns_none_for_unknown_engine(
    orm: PostgresOrmInterface, orm_project_id: UUID
) -> None:
    repo = PostgresEngineHealthRepository(orm)
    assert await repo.get(orm_project_id, "nonexistent") is None


async def test_window_exhausted_with_resets_at_is_allowed(
    orm: PostgresOrmInterface, orm_project_id: UUID
) -> None:
    repo = PostgresEngineHealthRepository(orm)
    resets_at = NOW + timedelta(minutes=5)

    written = await repo.upsert(
        _record(
            orm_project_id,
            circuit="open",
            capacity_state="WindowExhausted",
            resets_at=resets_at,
        )
    )

    assert written.resets_at == resets_at


async def test_credits_exhausted_with_a_resets_at_violates_the_db_check_constraint(
    orm: PostgresOrmInterface, orm_project_id: UUID
) -> None:
    """The schema-level expression of the *loop family's hardest-won rule
    (data-model.md §3.8): a credits balance has no clock, and the database
    itself refuses to represent one."""
    repo = PostgresEngineHealthRepository(orm)

    with pytest.raises(IntegrityError) as caught:
        await repo.upsert(
            _record(
                orm_project_id,
                circuit="open",
                capacity_state="CreditsExhausted",
                resets_at=NOW + timedelta(minutes=5),
            )
        )

    assert getattr(caught.value.orig, "sqlstate", None) == "23514"
    assert "credits_never_have_a_deadline" in str(caught.value)
    assert await repo.list_for_project(orm_project_id) == ()


async def test_credits_exhausted_without_a_resets_at_is_allowed(
    orm: PostgresOrmInterface, orm_project_id: UUID
) -> None:
    repo = PostgresEngineHealthRepository(orm)

    written = await repo.upsert(
        _record(orm_project_id, circuit="open", capacity_state="CreditsExhausted", resets_at=None)
    )

    assert written.capacity_state == "CreditsExhausted"
    assert written.resets_at is None


async def test_probe_scheduling_round_trip_for_window_exhausted(
    orm: PostgresOrmInterface, orm_project_id: UUID
) -> None:
    """Integration of domain/circuit.py::schedule_probe with real
    persistence: a WindowExhausted probe is a DeadlineProbe, and it
    persists with its resets_at intact."""
    repo = PostgresEngineHealthRepository(orm)
    resets_at = NOW + timedelta(minutes=10)
    capacity = WindowExhausted(resets_at=resets_at, rate_limit_type="rpm")

    probe = Circuit.schedule_probe(capacity, now=NOW, attempt=0)
    assert isinstance(probe, DeadlineProbe)

    written = await repo.upsert(
        _record(
            orm_project_id,
            circuit="open",
            capacity_state="WindowExhausted",
            resets_at=resets_at,
            probe_next_at=probe.at,
            probe_attempt=0,
        )
    )

    assert written.probe_next_at == probe.at
    assert written.resets_at == resets_at


async def test_upsert_raises_lookup_error_when_no_row_comes_back() -> None:
    repo = PostgresEngineHealthRepository(FakeOrm(FakeResult()))

    with pytest.raises(LookupError, match="upsert"):
        await repo.upsert(_record(UUID(int=0)))


async def test_probe_scheduling_round_trip_for_credits_exhausted_never_persists_a_deadline(
    orm: PostgresOrmInterface, orm_project_id: UUID
) -> None:
    """The other half of the same property: a CreditsExhausted probe is a
    BackoffProbe with no deadline, and persisting it faithfully (resets_at
    left NULL) is exactly what the CHECK constraint requires."""
    repo = PostgresEngineHealthRepository(orm)
    capacity = CreditsExhausted(can_purchase=True)

    probe = Circuit.schedule_probe(capacity, now=NOW, attempt=2)
    assert isinstance(probe, BackoffProbe)

    written = await repo.upsert(
        _record(
            orm_project_id,
            circuit="open",
            capacity_state="CreditsExhausted",
            resets_at=None,
            probe_next_at=probe.next_at,
            probe_attempt=probe.attempt,
        )
    )

    assert written.probe_next_at == probe.next_at
    assert written.resets_at is None
    assert written.probe_attempt == 2


async def test_row_engine_id_is_a_real_engine_id_enum(
    orm: PostgresOrmInterface, orm_project_id: UUID
) -> None:
    """Regression: the engine_id column is text; leaving the raw str on the
    record propagated into RotationCursor and crashed update_many's `.value`
    access the first time EngineSelector ran against real Postgres."""
    repo = PostgresEngineHealthRepository(orm)
    await repo.upsert(_record(orm_project_id))

    fetched = await repo.get(orm_project_id, "claudeloop")
    assert fetched is not None
    assert isinstance(fetched.engine_id, EngineId)
    listed = await repo.list_for_project(orm_project_id)
    assert all(isinstance(r.engine_id, EngineId) for r in listed)


async def test_health_engine_id_survives_rotation_cursor_round_trip(
    orm: PostgresOrmInterface, orm_project_id: UUID
) -> None:
    """The exact production crash path: EngineSelector builds RotationCursors
    from health-record engine ids and calls update_many, which needs
    `.value`. A raw str here raised AttributeError before the fix."""
    health = PostgresEngineHealthRepository(orm)
    await health.upsert(_record(orm_project_id))
    record = (await health.list_for_project(orm_project_id))[0]

    cursors = PostgresRotationCursorRepository(orm)
    await cursors.update_many(
        orm_project_id,
        (
            RotationCursor(
                project_id=orm_project_id, engine_id=record.engine_id, current=7, order=0
            ),
        ),
    )

    fetched = await cursors.get(orm_project_id, EngineId.CLAUDELOOP)
    assert fetched is not None
    assert fetched.current == 7


async def _changes(pool: asyncpg.Pool, project_id: UUID) -> list[dict[str, object]]:
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            "SELECT payload FROM event WHERE project_id = $1 AND kind = 'EngineHealthChanged'"
            " ORDER BY seq",
            project_id,
        )
    return [json.loads(row["payload"]) for row in rows]


async def test_an_opening_and_a_closing_circuit_are_both_ledgered(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    repo = PostgresEngineHealthRepository(migrated_pool)
    await repo.upsert(_record(project_id))
    await repo.upsert(
        _record(project_id, circuit="open", capacity_state="CreditsExhausted", consecutive_fail=1)
    )
    await repo.upsert(_record(project_id))

    first, opened, closed = await _changes(migrated_pool, project_id)
    assert first["before"] is None
    assert opened["changed"] == ["circuit", "capacity_state", "consecutive_fail"]
    assert opened["after"]["circuit"] == "open"  # type: ignore[index]
    assert "resets_at" not in opened["after"]  # type: ignore[operator]
    assert closed["after"]["circuit"] == "closed"  # type: ignore[index]


async def test_a_selection_or_a_recheck_ledgers_nothing_more(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    repo = PostgresEngineHealthRepository(migrated_pool)
    await repo.upsert(_record(project_id))
    await repo.upsert(_record(project_id, selected_count=4))
    await repo.upsert(_record(project_id, auth_ok_at=NOW + timedelta(hours=1)))

    assert len(await _changes(migrated_pool, project_id)) == 1


async def test_a_refused_write_ledgers_nothing(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    repo = PostgresEngineHealthRepository(migrated_pool)

    with pytest.raises(IntegrityError):
        await repo.upsert(_record(project_id, capacity_state="CreditsExhausted", resets_at=NOW))

    assert await _changes(migrated_pool, project_id) == []


async def test_conformance_pass_is_the_newest_pass_of_that_engine_build(
    orm: PostgresOrmInterface, orm_project_id: UUID
) -> None:
    repo = PostgresEngineHealthRepository(orm)
    await repo.upsert(_record(orm_project_id))

    assert await repo.conformance_pass("claudeloop", "1.2.3") == NOW
    assert await repo.conformance_pass("claudeloop", "9.9.9") is None
    assert await repo.conformance_pass("codexloop", "1.2.3") is None

    await repo.upsert(_record(orm_project_id, conformance_ok=False))

    assert await repo.conformance_pass("claudeloop", "1.2.3") is None
