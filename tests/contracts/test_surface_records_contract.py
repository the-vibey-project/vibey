# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Contract: the in-memory surface stores behave like the PostgreSQL ones.

The tests use only the interfaces.
"""

from dataclasses import fields
from datetime import UTC, datetime, timedelta
from typing import Any, NamedTuple
from uuid import uuid4

import pytest

from tests.contracts.conftest import backends
from tests.fakes.surface_records import (
    InMemorySurfaceDeadLetterRepository,
    InMemorySurfaceOperationRepository,
)
from vibey.infrastructure.engine.models.surface_dead_letter_entry import SurfaceDeadLetterEntry
from vibey.infrastructure.engine.models.surface_operation_state import SurfaceOperationState
from vibey.infrastructure.engine.repositories.postgres_surface_dead_letter_repository import (
    PostgresSurfaceDeadLetterRepository,
)
from vibey.infrastructure.engine.repositories.postgres_surface_operation_repository import (
    PostgresSurfaceOperationRepository,
)

_AT = datetime(2026, 12, 23, 12, 0, tzinfo=UTC)


class Stores(NamedTuple):
    operations: Any
    dead: Any


@pytest.fixture(params=backends())
def stores(request: pytest.FixtureRequest) -> Stores:
    if request.param == "memory":
        return Stores(InMemorySurfaceOperationRepository(), InMemorySurfaceDeadLetterRepository())
    database = request.getfixturevalue("migrated_pool")
    return Stores(
        PostgresSurfaceOperationRepository(database),
        PostgresSurfaceDeadLetterRepository(database),
    )


async def _start(stores: Stores, op_id: str) -> bool:
    return bool(
        await stores.operations.start(
            surface="docs",
            op_id=op_id,
            operation="create_page",
            request_digest="sha",
            request_id="req-1",
            instance="lane-a",
        )
    )


async def _restart(stores: Stores, op_id: str) -> bool:
    return bool(
        await stores.operations.restart(
            surface="docs", op_id=op_id, request_id="req-2", instance="lane-b"
        )
    )


def _entry(dedupe_key: str, **changes: Any) -> SurfaceDeadLetterEntry:
    values: dict[str, Any] = {
        "surface": "tracker",
        "operation": "create_ticket",
        "op_id": "op-1",
        "request_id": "req-1",
        "dedupe_key": dedupe_key,
        "reason": "failed",
        "detail": "boom",
        "attempts": 3,
        "delivery_count": 1,
        "instance": "lane-a",
        "dead_lettered_at": _AT,
        "request": {"labels": ["a"]},
        "retained": True,
    }
    return SurfaceDeadLetterEntry(**{**values, **changes})


def _evidence(source: object) -> dict[str, object]:
    return {field.name: getattr(source, field.name) for field in fields(SurfaceDeadLetterEntry)}


async def test_start_is_won_once(stores: Stores) -> None:
    assert await _start(stores, "op-1") is True
    assert await _start(stores, "op-1") is False

    found = await stores.operations.get("docs", "op-1")
    assert (found.state, found.attempts, found.result, found.detail) == (
        SurfaceOperationState.STARTED,
        1,
        None,
        "",
    )
    assert (found.operation, found.request_digest, found.request_id, found.instance) == (
        "create_page",
        "sha",
        "req-1",
        "lane-a",
    )
    assert found.created_at == found.updated_at
    assert await stores.operations.get("docs", "never") is None


async def test_finish_done_keeps_the_result_and_other_states_do_not(stores: Stores) -> None:
    await _start(stores, "done")
    await _start(stores, "failed")
    finish = stores.operations.finish

    assert await finish(
        surface="docs", op_id="done", state=SurfaceOperationState.DONE, result=("p", 9)
    )
    assert await finish(
        surface="docs",
        op_id="failed",
        state=SurfaceOperationState.FAILED,
        result="dropped",
        detail="x" * 2500,
    )
    assert not await finish(surface="docs", op_id="never", state=SurfaceOperationState.DONE)
    with pytest.raises(ValueError, match="start"):
        await finish(surface="docs", op_id="done", state=SurfaceOperationState.STARTED)

    done = await stores.operations.get("docs", "done")
    failed = await stores.operations.get("docs", "failed")
    # A result comes back as JSON would give it: the tuple is a list.
    assert (done.state, done.result) == (SurfaceOperationState.DONE, ["p", 9])
    assert (failed.result, failed.detail) == (None, "x" * 2000)


async def test_a_finish_that_expects_a_state_leaves_any_other_alone(stores: Stores) -> None:
    await _start(stores, "op-1")
    finish = stores.operations.finish
    started, done = SurfaceOperationState.STARTED, SurfaceOperationState.DONE

    assert await finish(surface="docs", op_id="op-1", state=done, result="7", expected=started)
    assert not await finish(
        surface="docs", op_id="op-1", state=SurfaceOperationState.PARKED, expected=started
    )

    found = await stores.operations.get("docs", "op-1")
    assert (found.state, found.result) == (done, "7")


async def test_restart_moves_failed_and_parked_only(stores: Stores) -> None:
    for op_id, state in (
        ("failed", SurfaceOperationState.FAILED),
        ("parked", SurfaceOperationState.PARKED),
        ("done", SurfaceOperationState.DONE),
    ):
        await _start(stores, op_id)
        await stores.operations.finish(surface="docs", op_id=op_id, state=state, detail="why")
    await _start(stores, "started")

    assert await _restart(stores, "failed") is True
    assert await _restart(stores, "parked") is True
    assert await _restart(stores, "done") is False
    assert await _restart(stores, "started") is False
    assert await _restart(stores, "never") is False

    moved = await stores.operations.get("docs", "parked")
    assert (moved.state, moved.attempts, moved.detail, moved.request_id, moved.instance) == (
        SurfaceOperationState.STARTED,
        2,
        "",
        "req-2",
        "lane-b",
    )


async def test_a_dead_letter_is_recorded_once_per_dedupe_key(stores: Stores) -> None:
    assert await stores.dead.record(_entry("k", detail="x" * 2500)) is True
    assert await stores.dead.record(_entry("k", detail="other")) is False
    assert await stores.dead.record(_entry("k", surface="docs")) is True

    (tracker,) = await stores.dead.recent(surface="tracker")
    assert _evidence(tracker) == _evidence(_entry("k", detail="x" * 2000))
    assert (tracker.answered_at, tracker.answered_by, tracker.requeue_request_id) == (
        None,
        None,
        None,
    )
    assert await stores.dead.get(tracker.id) == tracker
    assert await stores.dead.get(uuid4()) is None


async def test_recent_orders_newest_first_and_hides_answered(stores: Stores) -> None:
    await stores.dead.record(_entry("older", dead_lettered_at=_AT - timedelta(hours=1)))
    await stores.dead.record(_entry("newer"))
    await stores.dead.record(_entry("newest", dead_lettered_at=_AT + timedelta(hours=1)))
    newest, _newer, _older = await stores.dead.recent()

    await stores.dead.mark_answered(newest.id, answered_by="adam", requeue_request_id=None, at=_AT)

    async def keys(**asked: Any) -> list[str]:
        return [row.dedupe_key for row in await stores.dead.recent(**asked)]

    assert await keys() == ["newer", "older"]
    assert await keys(include_answered=True) == ["newest", "newer", "older"]
    assert await keys(limit=1) == ["newer"]
    assert await keys(surface="docs") == []


async def test_answering_is_once_and_keeps_the_evidence(stores: Stores) -> None:
    await stores.dead.record(_entry("k"))
    (before,) = await stores.dead.recent()

    assert await stores.dead.mark_answered(
        before.id, answered_by="adam", requeue_request_id="req-2", at=_AT
    )
    assert not await stores.dead.mark_answered(
        before.id, answered_by="other", requeue_request_id=None, at=_AT
    )
    assert not await stores.dead.mark_answered(
        uuid4(), answered_by="adam", requeue_request_id=None, at=_AT
    )

    after = await stores.dead.get(before.id)
    assert (after.answered_by, after.requeue_request_id, after.answered_at) == (
        "adam",
        "req-2",
        _AT,
    )
    assert _evidence(after) == _evidence(before)
    assert after.recorded_at == before.recorded_at


async def test_limits_and_empty_answerer_are_refused(stores: Stores) -> None:
    for limit in (0, 1001):
        with pytest.raises(ValueError, match="limit"):
            await stores.dead.recent(limit=limit)
    with pytest.raises(ValueError, match="answered_by"):
        await stores.dead.mark_answered(uuid4(), answered_by="", requeue_request_id=None, at=_AT)
