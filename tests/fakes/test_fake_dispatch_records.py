# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The in-memory dispatch records behave as the PostgreSQL ones do."""

from datetime import timedelta
from uuid import UUID, uuid4

import pytest

from tests.fakes.dispatch_records import FakeDispatchingJobRecords, FakeDispatchOutboxWriter
from vibey.application.engine.contracts.enqueue_request import EnqueueRequest
from vibey.application.engine.services.interfaces.job_repository_interface import (
    JobRepositoryInterface,
)
from vibey.domain.engine.models.phase import Phase

LEASE = timedelta(seconds=30)


def _request(project_id: UUID, subject: str, **overrides: object) -> EnqueueRequest:
    fields: dict[str, object] = {
        "project_id": project_id,
        "cycle": 1,
        "phase": Phase.BUILD,
        "kind": "build.implement",
        "idempotency_key": subject,
        "payload": {},
    }
    return EnqueueRequest(**{**fields, **overrides})  # type: ignore[arg-type]


PROJECT = uuid4()


def _records():  # type: ignore[no-untyped-def]
    writer = FakeDispatchOutboxWriter()

    async def written() -> list[tuple[UUID, int]]:
        return [(d.job_id, d.dispatch_seq) for d in writer.written]

    return FakeDispatchingJobRecords(writer=writer), written


async def test_claimable_enqueue_writes_one_dispatch() -> None:
    records, written = _records()
    job = await records.enqueue(_request(PROJECT, "a"))

    assert await written() == [(job.id, 1)]


async def test_replayed_enqueue_writes_nothing_more() -> None:
    records, written = _records()
    job = await records.enqueue(_request(PROJECT, "a"))
    await records.enqueue(_request(PROJECT, "a"))

    assert await written() == [(job.id, 1)]


async def test_blocked_enqueue_writes_no_dispatch() -> None:
    records, written = _records()
    first = await records.enqueue(_request(PROJECT, "a"))
    await records.enqueue(_request(PROJECT, "b", depends_on=(first.id,)))

    assert await written() == [(first.id, 1)]


async def test_batch_dispatches_only_its_claimable_rows() -> None:
    records, written = _records()
    first, _ = await records.enqueue_batch(
        (_request(PROJECT, "a"), _request(PROJECT, "b", depends_on_keys=("a",)))
    )

    assert await written() == [(first.id, 1)]


async def test_rolled_back_batch_leaves_no_outbox_rows() -> None:
    records, written = _records()
    with pytest.raises(LookupError):
        await records.enqueue_batch(
            (_request(PROJECT, "a"), _request(PROJECT, "b", depends_on_keys=("gone",)))
        )

    assert await written() == []


async def test_ack_releases_the_dependents_it_unblocks() -> None:
    records, written = _records()
    first, second = await records.enqueue_batch(
        (_request(PROJECT, "a"), _request(PROJECT, "b", depends_on_keys=("a",)))
    )
    assert await records.claim(PROJECT, owner="w1", lease=LEASE) is not None

    acked, released = await records.ack_and_release(first.id, owner="w1")

    assert acked is True
    assert [(d.job_id, d.dispatch_seq) for d in released] == [(second.id, 1)]
    assert await written() == [(first.id, 1), (second.id, 1)]


async def test_non_owner_ack_releases_nothing() -> None:
    records, written = _records()
    first, _ = await records.enqueue_batch(
        (_request(PROJECT, "a"), _request(PROJECT, "b", depends_on_keys=("a",)))
    )
    assert await records.claim(PROJECT, owner="w1", lease=LEASE) is not None

    assert await records.ack_and_release(first.id, owner="other") == (False, ())
    assert await records.ack(first.id, owner="other") is False
    assert await written() == [(first.id, 1)]


async def test_second_of_two_dependencies_releases() -> None:
    records, written = _records()
    one = await records.enqueue(_request(PROJECT, "one"))
    two = await records.enqueue(_request(PROJECT, "two"))
    both = await records.enqueue(_request(PROJECT, "both", depends_on=(one.id, two.id)))
    released = []
    for _ in range(2):
        claimed = await records.claim(PROJECT, owner="w1", lease=LEASE)
        assert claimed is not None
        released += [d.job_id for d in (await records.ack_and_release(claimed.id, owner="w1"))[1]]

    assert released == [both.id]


async def test_records_satisfy_the_job_repository_protocol() -> None:
    records, _ = _records()

    assert isinstance(records, JobRepositoryInterface)
