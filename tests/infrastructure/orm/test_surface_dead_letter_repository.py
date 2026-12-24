# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The dead-letter store's statements, read off the seam (no database)."""

from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

import pytest
from sqlalchemy.dialects import postgresql

from tests.fakes.orm import FakeOrm, FakeResult
from vibey.infrastructure.engine.models.surface_dead_letter_entry import SurfaceDeadLetterEntry
from vibey.infrastructure.engine.repositories.interfaces.postgres_surface_dead_letter_repository_interface import (
    PostgresSurfaceDeadLetterRepositoryInterface,
)
from vibey.infrastructure.engine.repositories.interfaces.surface_dead_letter_row_mapper_interface import (
    SurfaceDeadLetterRowMapperInterface,
)
from vibey.infrastructure.engine.repositories.postgres_surface_dead_letter_repository import (
    PostgresSurfaceDeadLetterRepository,
)
from vibey.infrastructure.engine.repositories.surface_dead_letter_row_mapper import (
    SurfaceDeadLetterRowMapper,
)

_AT = datetime(2026, 12, 23, 12, 0, tzinfo=UTC)


def _entry(**changes: Any) -> SurfaceDeadLetterEntry:
    values: dict[str, Any] = {
        "surface": "tracker",
        "operation": "create_ticket",
        "op_id": "op-1",
        "request_id": "req-1",
        "dedupe_key": "op-1:failed",
        "reason": "failed",
        "detail": "boom",
        "attempts": 3,
        "delivery_count": 1,
        "instance": "lane-a",
        "dead_lettered_at": _AT,
        "request": {"title": "t"},
        "retained": True,
    }
    return SurfaceDeadLetterEntry(**{**values, **changes})


def _sql(statement: object) -> tuple[str, dict[str, Any]]:
    compiled = statement.compile(dialect=postgresql.dialect())  # type: ignore[attr-defined]
    return " ".join(str(compiled).split()), dict(compiled.params)


async def test_record_inserts_once_per_dedupe_key() -> None:
    orm = FakeOrm(FakeResult([{"id": uuid4()}]), FakeResult())
    store = PostgresSurfaceDeadLetterRepository(orm)

    assert await store.record(_entry(detail="x" * 2500)) is True
    assert await store.record(_entry()) is False

    sql, params = _sql(orm.connection.statements[0])
    assert "ON CONFLICT (surface, dedupe_key) DO NOTHING RETURNING surface_dead_letter.id" in sql
    assert params["detail"] == "x" * 2000
    assert params["request"] == {"title": "t"}


async def test_mark_answered_only_touches_an_open_row() -> None:
    orm = FakeOrm(FakeResult([{"id": uuid4()}]), FakeResult())
    store = PostgresSurfaceDeadLetterRepository(orm)

    answered = {"answered_by": "adam", "requeue_request_id": None, "at": _AT}
    assert await store.mark_answered(uuid4(), **answered) is True
    assert await store.mark_answered(uuid4(), **answered) is False

    sql, _ = _sql(orm.connection.statements[0])
    assert "surface_dead_letter.answered_at IS NULL" in sql
    assert sql.startswith(
        "UPDATE surface_dead_letter SET answered_at=%(answered_at)s, "
        "answered_by=%(answered_by)s, requeue_request_id=%(requeue_request_id)s WHERE"
    )


async def test_recent_orders_and_filters() -> None:
    orm = FakeOrm()
    store = PostgresSurfaceDeadLetterRepository(orm)

    assert await store.recent() == ()
    await store.recent(surface="docs", include_answered=True, limit=5)

    narrowed, narrowed_params = _sql(orm.connection.statements[0])
    everything, everything_params = _sql(orm.connection.statements[1])
    order = "ORDER BY surface_dead_letter.dead_lettered_at DESC, surface_dead_letter.id DESC"
    assert order in narrowed and order in everything
    assert "answered_at IS NULL" in narrowed and "answered_at IS NULL" not in everything
    assert "surface_dead_letter.surface =" in everything
    assert "surface_dead_letter.surface =" not in narrowed
    assert 100 in narrowed_params.values() and 5 in everything_params.values()


async def test_arguments_are_validated() -> None:
    orm = FakeOrm()
    store = PostgresSurfaceDeadLetterRepository(orm)

    for limit in (0, 1001):
        with pytest.raises(ValueError, match="limit"):
            await store.recent(limit=limit)
    with pytest.raises(ValueError, match="answered_by"):
        await store.mark_answered(uuid4(), answered_by="", requeue_request_id=None, at=_AT)
    assert orm.connection.statements == []


async def test_get_answers_none_for_an_unknown_id() -> None:
    assert await PostgresSurfaceDeadLetterRepository(FakeOrm()).get(uuid4()) is None


def test_the_mapper_reads_a_row_in_either_json_shape() -> None:
    row = {
        "id": uuid4(),
        "surface": "tracker",
        "operation": "create_ticket",
        "op_id": "op-1",
        "request_id": "req-1",
        "dedupe_key": "op-1:failed",
        "reason": "failed",
        "detail": "boom",
        "attempts": 3,
        "delivery_count": 1,
        "instance": "lane-a",
        "dead_lettered_at": _AT,
        "request": '{"title": "t"}',
        "retained": True,
        "recorded_at": _AT,
        "answered_at": None,
        "answered_by": None,
        "requeue_request_id": None,
    }

    record = SurfaceDeadLetterRowMapper().to_record(row)

    assert record.id == row["id"]
    assert record.request == {"title": "t"}
    assert (record.recorded_at, record.answered_at, record.attempts) == (_AT, None, 3)


def test_repository_and_mapper_satisfy_their_interfaces() -> None:
    assert isinstance(
        PostgresSurfaceDeadLetterRepository(FakeOrm()), PostgresSurfaceDeadLetterRepositoryInterface
    )
    assert isinstance(SurfaceDeadLetterRowMapper(), SurfaceDeadLetterRowMapperInterface)
