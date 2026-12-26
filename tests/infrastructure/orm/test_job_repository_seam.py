# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Enqueue and the read methods of the job repository go through the ORM seam (#594; no database)."""

from uuid import uuid4

import pytest

from tests.fakes.orm import FakeOrm, FakeResult
from vibey.application.engine.contracts.enqueue_request import EnqueueRequest
from vibey.domain.engine.models.phase import Phase
from vibey.infrastructure.engine.repositories.postgres_job_repository import PostgresJobRepository


def _request() -> EnqueueRequest:
    return EnqueueRequest(
        project_id=uuid4(),
        cycle=1,
        phase=Phase.BUILD,
        kind="implement",
        work_item_id=None,
        payload={},
        requirement={},
        idempotency_key="k",
    )


async def test_the_reads_use_the_seam_and_need_no_pool_of_their_own() -> None:
    orm = FakeOrm(FakeResult(), FakeResult(), FakeResult(scalar=3), FakeResult())
    repo = PostgresJobRepository(orm)

    assert await repo.get(uuid4()) is None
    assert await repo.list_for_cycle(uuid4(), cycle=1, kind="implement") == ()
    assert await repo.count_unsettled(uuid4(), cycle=1, phase=Phase.BUILD) == 3
    assert set((await repo.queue_depth(uuid4())).values()) == {0}
    assert len(orm.connection.statements) == 4


async def test_a_conflict_with_no_row_to_return_is_a_lookup_error() -> None:
    repo = PostgresJobRepository(FakeOrm(FakeResult(), FakeResult()))

    with pytest.raises(LookupError, match="conflicting idempotency key"):
        await repo.enqueue(_request())


async def test_a_dependency_key_naming_nothing_stops_before_the_insert() -> None:
    orm = FakeOrm(FakeResult(scalar=None))
    repo = PostgresJobRepository(orm)
    request = _request()

    with pytest.raises(LookupError, match="depends_on_keys names 'gone'"):
        await repo.enqueue_batch(
            (EnqueueRequest(**{**_fields(request), "depends_on_keys": ("gone",)}),)
        )
    assert len(orm.connection.statements) == 1


def _fields(request: EnqueueRequest) -> dict[str, object]:
    return {name: getattr(request, name) for name in request.__dataclass_fields__}
