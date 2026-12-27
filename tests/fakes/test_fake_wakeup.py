# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The wake-up, handler and handler-factory fakes (#415)."""

import asyncio
from datetime import timedelta
from uuid import uuid4

import pytest

from tests.fakes.queue import (
    FakeJobHandlerFactory,
    FakeJobRepository,
    InMemoryJobReadyNotifier,
    InMemoryQueueStore,
    ScriptedJobHandler,
    make_job,
)
from vibey.application.engine.contracts.enqueue_request import EnqueueRequest
from vibey.application.engine.models.success import Success
from vibey.domain.engine.models.phase import Phase

_SOON = timedelta(seconds=5)


async def _waiting(notifier: InMemoryJobReadyNotifier, project: object) -> "asyncio.Task[bool]":
    task = asyncio.create_task(notifier.wait_for_job_ready(project, timeout=_SOON))  # type: ignore[arg-type]
    await asyncio.sleep(0)
    return task


async def test_notify_wakes_a_waiter() -> None:
    notifier, mine, other = InMemoryJobReadyNotifier(), uuid4(), uuid4()
    waiter = await _waiting(notifier, mine)
    every = await _waiting(notifier, None)
    bystander = await _waiting(notifier, other)

    assert notifier.notify(mine) == 2
    assert await waiter and await every
    assert not bystander.done()
    assert notifier.notify(other) == 1 and await bystander


async def test_wait_times_out_and_cleans_up() -> None:
    notifier = InMemoryJobReadyNotifier()
    project = uuid4()

    assert await notifier.wait_for_job_ready(project, timeout=timedelta(0)) is False
    assert notifier.notify(project) == 0


async def test_a_notification_with_no_waiter_is_missed_not_buffered() -> None:
    notifier = InMemoryJobReadyNotifier()
    project = uuid4()

    notifier.notify(project)

    assert notifier.missed == 1
    assert await notifier.wait_for_job_ready(project, timeout=timedelta(0)) is False


async def test_the_fake_queue_announces_through_the_notifier() -> None:
    notifier, project = InMemoryJobReadyNotifier(), uuid4()
    jobs = FakeJobRepository(store=InMemoryQueueStore(on_ready=notifier.notify))
    waiter = await _waiting(notifier, project)

    await jobs.enqueue(
        EnqueueRequest(
            project_id=project,
            cycle=1,
            phase=Phase.BUILD,
            kind="build.implement",
            work_item_id=None,
            payload={},
            requirement={},
            idempotency_key="k",
            max_attempts=3,
        )
    )

    assert await waiter


async def test_handler_factory_routes_by_kind() -> None:
    build, fallback = ScriptedJobHandler(Success()), ScriptedJobHandler(Success())
    factory = FakeJobHandlerFactory({"build.implement": build}, default=fallback)
    known = make_job(uuid4())
    unknown = make_job(uuid4(), kind="design.ask")

    assert await factory.create(known) is build
    assert await factory.create(unknown) is fallback
    assert factory.created == [(known.id, known.kind), (unknown.id, unknown.kind)]
    with pytest.raises(LookupError):
        await FakeJobHandlerFactory({}).create(known)


async def test_scripted_handler_repeats_its_last_outcome() -> None:
    first, last = Success(), Success()
    handler = ScriptedJobHandler(first, last)
    job = make_job(uuid4())

    outcomes = [await handler.handle(job) for _ in range(3)]

    assert outcomes[0] is first and outcomes[1] is last and outcomes[2] is last
    assert handler.handled == [job, job, job]
