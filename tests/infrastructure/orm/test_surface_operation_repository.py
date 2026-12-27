# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The guarded-operation store's statements, read off the seam (no database)."""

from datetime import UTC, datetime
from typing import Any

import pytest
from sqlalchemy.dialects import postgresql

from tests.fakes.orm import FakeOrm, FakeResult
from vibey.infrastructure.engine.models.surface_operation_state import SurfaceOperationState
from vibey.infrastructure.engine.repositories.interfaces.postgres_surface_operation_repository_interface import (
    PostgresSurfaceOperationRepositoryInterface,
)
from vibey.infrastructure.engine.repositories.interfaces.surface_operation_row_mapper_interface import (
    SurfaceOperationRowMapperInterface,
)
from vibey.infrastructure.engine.repositories.postgres_surface_operation_repository import (
    PostgresSurfaceOperationRepository,
)
from vibey.infrastructure.engine.repositories.surface_operation_row_mapper import (
    SurfaceOperationRowMapper,
)

_AT = datetime(2026, 12, 23, 12, 0, tzinfo=UTC)
_WON = FakeResult([{"op_id": "op-1"}])
_START: dict[str, str] = {
    "surface": "email",
    "op_id": "op-1",
    "operation": "send_email",
    "request_digest": "sha",
    "request_id": "req-1",
    "instance": "lane-a",
}


def _sql(statement: object) -> tuple[str, dict[str, Any]]:
    compiled = statement.compile(dialect=postgresql.dialect())  # type: ignore[attr-defined]
    return " ".join(str(compiled).split()), dict(compiled.params)


async def test_start_inserts_once_on_conflict_do_nothing() -> None:
    orm = FakeOrm(_WON, FakeResult())
    store = PostgresSurfaceOperationRepository(orm)

    assert await store.start(**_START) is True
    assert await store.start(**_START) is False

    sql, params = _sql(orm.connection.statements[0])
    assert "ON CONFLICT (surface, op_id) DO NOTHING RETURNING surface_operation.op_id" in sql
    assert (params["state"], params["attempts"]) == ("started", 1)


async def test_restart_only_moves_failed_or_parked() -> None:
    orm = FakeOrm(_WON, FakeResult())
    store = PostgresSurfaceOperationRepository(orm)
    again = {"surface": "email", "op_id": "op-1", "request_id": "req-2", "instance": "lane-b"}

    assert await store.restart(**again) is True
    assert await store.restart(**again) is False

    sql, params = _sql(orm.connection.statements[0])
    assert "surface_operation.state IN" in sql
    assert ["failed", "parked"] in params.values()
    assert "attempts=(surface_operation.attempts +" in sql and "updated_at=now()" in sql


async def test_finish_wraps_the_result_and_refuses_started() -> None:
    orm = FakeOrm(_WON, FakeResult())
    store = PostgresSurfaceOperationRepository(orm)
    where = {"surface": "docs", "op_id": "op-1"}

    assert await store.finish(**where, state=SurfaceOperationState.DONE, result="7") is True
    assert not await store.finish(
        **where, state=SurfaceOperationState.FAILED, result="ignored", detail="x" * 2500
    )
    with pytest.raises(ValueError, match="start"):
        await store.finish(**where, state=SurfaceOperationState.STARTED)

    done, done_params = _sql(orm.connection.statements[0])
    failed, failed_params = _sql(orm.connection.statements[1])
    assert done_params["result"] == {"value": "7"}
    assert "result=NULL" in failed
    assert failed_params["detail"] == "x" * 2000
    assert len(orm.connection.statements) == 2


@pytest.mark.parametrize(
    ("stored", "expected"),
    [({"value": "7"}, "7"), ('{"value": "7"}', "7"), ({"value": None}, None), (None, None)],
)
def test_the_mapper_reads_decoded_and_text_json(stored: object, expected: object) -> None:
    row = {
        **_START,
        "state": "done",
        "result": stored,
        "detail": "",
        "attempts": 1,
        "created_at": _AT,
        "updated_at": _AT,
    }

    record = SurfaceOperationRowMapper().to_record(row)

    assert record.result == expected
    assert record.state is SurfaceOperationState.DONE
    assert (record.op_id, record.created_at, record.attempts) == ("op-1", _AT, 1)


async def test_get_answers_none_for_an_unknown_operation() -> None:
    assert await PostgresSurfaceOperationRepository(FakeOrm()).get("email", "nope") is None


def test_repository_and_mapper_satisfy_their_interfaces() -> None:
    assert isinstance(
        PostgresSurfaceOperationRepository(FakeOrm()), PostgresSurfaceOperationRepositoryInterface
    )
    assert isinstance(SurfaceOperationRowMapper(), SurfaceOperationRowMapperInterface)
