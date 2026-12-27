# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The guarded-operation store against PostgreSQL, as the application role."""

from tests.infrastructure.db.migrated_database import MigratedDatabase
from vibey.infrastructure.engine.models.surface_operation_state import SurfaceOperationState
from vibey.infrastructure.engine.repositories.interfaces.postgres_orm_interface import (
    PostgresOrmInterface,
)
from vibey.infrastructure.engine.repositories.postgres_surface_operation_repository import (
    PostgresSurfaceOperationRepository,
)


async def _start(store: PostgresSurfaceOperationRepository, op_id: str) -> bool:
    return await store.start(
        surface="email",
        op_id=op_id,
        operation="send_email",
        request_digest="sha",
        request_id="req-1",
        instance="lane-a",
    )


async def _restart(store: PostgresSurfaceOperationRepository, op_id: str) -> bool:
    return await store.restart(surface="email", op_id=op_id, request_id="req-2", instance="lane-b")


async def test_start_is_won_once(orm: PostgresOrmInterface) -> None:
    store = PostgresSurfaceOperationRepository(orm)

    assert await _start(store, "once") is True
    assert await _start(store, "once") is False

    found = await store.get("email", "once")
    assert found is not None
    assert (found.state, found.attempts, found.result) == (SurfaceOperationState.STARTED, 1, None)
    assert await store.get("email", "never") is None


async def test_finish_then_get_round_trips_the_result(orm: PostgresOrmInterface) -> None:
    store = PostgresSurfaceOperationRepository(orm)
    await _start(store, "page")

    assert await store.finish(
        surface="email", op_id="page", state=SurfaceOperationState.DONE, result="page-9"
    )
    assert not await store.finish(surface="email", op_id="never", state=SurfaceOperationState.DONE)

    found = await store.get("email", "page")
    assert found is not None
    assert (found.state, found.result) == (SurfaceOperationState.DONE, "page-9")
    assert found.updated_at >= found.created_at


async def test_restart_moves_parked_and_failed_only(migrated_pool: MigratedDatabase) -> None:
    store = PostgresSurfaceOperationRepository(migrated_pool)
    for op_id in ("parked", "failed", "done", "started"):
        await _start(store, op_id)
    for op_id, state in (
        ("parked", SurfaceOperationState.PARKED),
        ("failed", SurfaceOperationState.FAILED),
        ("done", SurfaceOperationState.DONE),
    ):
        await store.finish(surface="email", op_id=op_id, state=state, detail="why")

    # A result that is not there is an empty column, not the JSON value `null`.
    assert (
        await migrated_pool.fetchval(
            "SELECT result IS NULL FROM surface_operation WHERE op_id = 'failed'"
        )
        is True
    )
    assert await _restart(store, "parked") is True
    assert await _restart(store, "failed") is True
    assert await _restart(store, "done") is False
    assert await _restart(store, "started") is False

    moved = await store.get("email", "parked")
    assert moved is not None
    assert (moved.state, moved.attempts, moved.detail, moved.request_id, moved.instance) == (
        SurfaceOperationState.STARTED,
        2,
        "",
        "req-2",
        "lane-b",
    )
