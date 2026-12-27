# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Enqueue and the read methods of the job repository go through the ORM seam (#594; no database)."""

from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

from tests.fakes.orm import FakeOrm, FakeResult
from vibey.application.engine.contracts.enqueue_request import EnqueueRequest
from vibey.domain.engine.models.engine_id import EngineId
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


async def test_the_claim_and_every_settlement_use_the_seam() -> None:
    project = uuid4()
    orm = FakeOrm(
        FakeResult(),  # claim: nothing ready
        FakeResult([{"project_id": project}]),  # claimable_projects
        FakeResult(),  # heartbeat: no row matched
        FakeResult(),  # ack: no row matched
        FakeResult(),  # nack: no row matched
        FakeResult(),  # park: no row matched
        FakeResult(),  # grant_attempts: no row matched
        FakeResult(),  # defer: no row matched
        FakeResult(rowcount=2),  # recover_leased
        FakeResult(scalar=4),  # count_leased
        FakeResult(rowcount=0),  # assign_engine: the lease was lost
    )
    # A ledgered settlement that does match is the database tests'.
    repo = PostgresJobRepository(orm)
    job = uuid4()
    lease = timedelta(seconds=30)

    assert await repo.claim(project, owner="a", lease=lease) is None
    assert await repo.claimable_projects() == (project,)
    assert await repo.heartbeat(job, owner="a", lease=lease) is False
    assert await repo.ack(job, owner="a") is False
    assert await repo.nack(job, owner="a", error={}) is False
    assert await repo.park(job, owner="a") is False
    assert await repo.grant_attempts(job, owner="a", max_attempts=5) is False
    assert await repo.defer(job, owner="a", retry_at=datetime.now(UTC), error={}) is False
    assert await repo.recover_leased(None) == 2
    assert await repo.count_leased(project) == 4
    assert await repo.assign_engine(job, owner="a", engine_id=EngineId.CLAUDELOOP) is False
    assert len(orm.connection.statements) == 11


class _NoExpiredLeases:
    async def reap_leases(self) -> tuple[()]:
        return ()


async def test_reap_goes_to_the_reaper_it_was_given() -> None:
    repo = PostgresJobRepository(FakeOrm(), reaper=_NoExpiredLeases())  # type: ignore[arg-type]

    assert await repo.reap() == 0
