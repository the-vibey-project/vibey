# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""An item that builds on another waits for it, before any engine is chosen."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest

from tests.application.fakes import FakeJobRepository, make_job
from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.models.defer import Defer
from vibey.application.engine.services.build_dependency_wait import BuildDependencyWait
from vibey.application.engine.services.deferring_handler import DeferringHandler
from vibey.application.engine.services.dependency_wait import DependencyWait
from vibey.domain.engine.models.job_state import JobState


class FixedClock:
    def now(self) -> datetime:
        return datetime(2026, 10, 11, 12, 0, tzinfo=UTC)


def _integrated(project: UUID, item: str, state: JobState) -> JobRecord:
    return replace(make_job(project, state=state), kind="build.integrate", work_item_id=item)


def _dependent(project: UUID, depends_on: object) -> JobRecord:
    return replace(
        make_job(project),
        work_item_id="c8",
        payload={"depends_on_items": depends_on},
    )


def test_the_default_poll_is_thirty_seconds() -> None:
    """Selah #56: a blocked item was claimed every five seconds, two events a time."""
    assert timedelta(seconds=30) == BuildDependencyWait.DEFAULT_DEPENDENCY_WAIT


@pytest.mark.parametrize("parked", ["ws", "c7"])
async def test_an_item_behind_an_open_gate_polls_far_less_often(parked: str) -> None:
    """Whether the gate is on the item waited for or on one that item waits for."""
    project = uuid4()
    blocker = replace(
        make_job(project, state=JobState.READY),
        kind="build.implement",
        work_item_id="c7",
        payload={"depends_on_items": ["ws"]},
    )
    held = replace(
        make_job(project, state=JobState.AWAITING_HUMAN), kind="build.verify", work_item_id=parked
    )
    waiter = DependencyWait(jobs=FakeJobRepository([blocker, held]), clock=FixedClock())

    deferral = await waiter.deferral(_dependent(project, ["c7"]))

    assert isinstance(deferral, Defer)
    assert deferral.retry_at == FixedClock().now() + timedelta(minutes=2)


async def test_only_dependencies_without_a_succeeded_integrate_are_unintegrated() -> None:
    project = uuid4()
    jobs = FakeJobRepository(
        [
            _integrated(project, "ws", JobState.SUCCEEDED),
            _integrated(project, "c7", JobState.READY),
        ]
    )

    assert await BuildDependencyWait.unintegrated_dependencies(
        jobs, _dependent(project, ["ws", "c7", "c9"])
    ) == (
        "c7",
        "c9",
    )


@pytest.mark.parametrize("depends_on", [None, "ws", [], 3])
async def test_a_job_without_a_list_of_dependencies_waits_for_nothing(depends_on: object) -> None:
    project = uuid4()

    assert (
        await BuildDependencyWait.unintegrated_dependencies(
            FakeJobRepository(), _dependent(project, depends_on)
        )
        == ()
    )


async def test_a_waiting_job_gets_a_defer_that_is_not_an_engine_signal() -> None:
    project = uuid4()
    waiter = DependencyWait(jobs=FakeJobRepository(), clock=FixedClock(), wait=timedelta(seconds=9))

    deferral = await waiter.deferral(_dependent(project, ["ws"]))

    assert isinstance(deferral, Defer)
    assert deferral.capacity is False
    assert deferral.retry_at == FixedClock().now() + timedelta(seconds=9)
    assert deferral.detail == "waiting for ws to be integrated, so this item builds on their code"
    assert deferral.waiting


async def test_a_job_whose_dependencies_are_integrated_does_not_wait() -> None:
    project = uuid4()
    jobs = FakeJobRepository([_integrated(project, "ws", JobState.SUCCEEDED)])

    assert (
        await DependencyWait(jobs=jobs, clock=FixedClock()).deferral(_dependent(project, ["ws"]))
        is None
    )


async def test_the_deferring_handler_returns_its_defer_and_nothing_else() -> None:
    deferral = Defer(retry_at=FixedClock().now(), detail="waiting")

    assert await DeferringHandler(deferral).handle(make_job(uuid4())) is deferral


async def test_a_dependency_shared_by_two_blockers_is_looked_at_once() -> None:
    project = uuid4()
    blockers = [
        replace(
            make_job(project),
            kind="build.implement",
            work_item_id=name,
            payload={"depends_on_items": ["ws"]},
        )
        for name in ("a", "b")
    ]
    waiter = DependencyWait(jobs=FakeJobRepository(blockers), clock=FixedClock())

    deferral = await waiter.deferral(_dependent(project, ["a", "b"]))

    assert isinstance(deferral, Defer)
    assert deferral.retry_at == FixedClock().now() + BuildDependencyWait.DEFAULT_DEPENDENCY_WAIT
