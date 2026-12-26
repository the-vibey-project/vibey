# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The running job is a declared, ambient scope (#522)."""

import asyncio

import pytest

from tests.application.test_worker import PROJECT_ID
from tests.fakes import FakeHumanGateRepository, FakeJobRepository
from tests.fakes.queue import make_job
from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.models.capacity_deferred import CapacityDeferred
from vibey.application.engine.models.success import Success
from vibey.application.engine.services.interfaces.job_scope_interface import JobScopeInterface
from vibey.application.engine.services.job_scope import JobScope
from vibey.application.engine.services.worker_loop import WorkerLoop


class _Reader:
    def __init__(self, scope: JobScopeInterface) -> None:
        self.scope = scope
        self.seen: JobRecord | None = None

    async def handle(self, job: JobRecord) -> Success:
        self.seen = self.scope.current()
        return Success()


class _Deferring(_Reader):
    async def handle(self, job: JobRecord) -> Success:
        await super().handle(job)
        raise CapacityDeferred(job.run_after, "no capacity")


def test_production_is_one_shared_scope() -> None:
    assert JobScope.production() is JobScope.production()


def test_nothing_is_bound_outside_a_job() -> None:
    assert JobScope().current() is None


def test_bound_exposes_the_job_and_nesting_restores_the_outer_one() -> None:
    scope, a, b = JobScope(), make_job(PROJECT_ID), make_job(PROJECT_ID)
    with scope.bound(a) as bound:
        assert bound is a
        assert scope.current() is a
        with scope.bound(b):
            assert scope.current() is b
        assert scope.current() is a
    assert scope.current() is None


def test_bound_restores_after_an_exception() -> None:
    scope = JobScope()
    with pytest.raises(ValueError), scope.bound(make_job(PROJECT_ID)):
        raise ValueError("boom")
    assert scope.current() is None


async def test_the_job_survives_awaits_and_reaches_tasks_created_inside() -> None:
    scope, job = JobScope(), make_job(PROJECT_ID)

    async def read() -> JobRecord | None:
        return scope.current()

    with scope.bound(job):
        await asyncio.sleep(0)
        assert scope.current() is job
        assert await asyncio.create_task(read()) is job


async def test_concurrent_jobs_each_see_their_own() -> None:
    scope, a, b = JobScope(), make_job(PROJECT_ID), make_job(PROJECT_ID)

    async def run(job: JobRecord) -> JobRecord | None:
        with scope.bound(job):
            await asyncio.sleep(0)
            return scope.current()

    assert await asyncio.gather(run(a), run(b)) == [a, b]


def test_two_scopes_never_share_a_job() -> None:
    first, second = JobScope(), JobScope()
    with first.bound(make_job(PROJECT_ID)):
        assert second.current() is None


@pytest.mark.parametrize("handler_class", [_Reader, _Deferring])
async def test_the_worker_binds_the_running_job_for_its_handler(
    handler_class: type[_Reader],
) -> None:
    scope, job = JobScope(), make_job(PROJECT_ID)
    handler = handler_class(scope)
    loop = WorkerLoop(
        jobs=FakeJobRepository([job]),
        gates=FakeHumanGateRepository(),
        handler=handler,
        owner="w1",
        scope=scope,
    )

    assert await loop.run_once(PROJECT_ID)

    assert handler.seen is not None and handler.seen.id == job.id
    assert scope.current() is None


async def test_the_worker_defaults_to_the_production_scope() -> None:
    job = make_job(PROJECT_ID)
    handler = _Reader(JobScope.production())
    loop = WorkerLoop(
        jobs=FakeJobRepository([job]),
        gates=FakeHumanGateRepository(),
        handler=handler,
        owner="w1",
    )

    assert await loop.run_once(PROJECT_ID)

    assert handler.seen is not None and handler.seen.id == job.id
    assert JobScope.production().current() is None


def test_scope_satisfies_its_interface() -> None:
    assert isinstance(JobScope(), JobScopeInterface)
