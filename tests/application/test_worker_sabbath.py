# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Sub-doctrine 8.i in the worker: no lease is claimed from sundown Friday to sundown
Saturday; the job waits where the queue put it, and the first poll after claims it."""

import asyncio
from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

import pytest

from tests.application.fakes import FakeHumanGateRepository, FakeJobRepository, make_job
from vibey.application.engine.models.model_reply_unreadable import ModelReplyUnreadable
from vibey.application.engine.models.no_usable_engine import NoUsableEngine
from vibey.application.engine.models.queue import Queue
from vibey.application.engine.models.success import Success
from vibey.application.engine.services.worker_loop import WorkerLoop
from vibey.domain.engine.models.job_state import JobState
from vibey.domain.engine.services.defect import Defect
from vibey.domain.engine.services.defect_answer_policy import DefectAnswerPolicy
from vibey.domain.engine.services.job import Job
from vibey.domain.gh.services.rest_window import RestWindow

PROJECT_ID = uuid4()
REST = RestWindow(
    datetime(2026, 9, 25, 23, 23, tzinfo=UTC),
    datetime(2026, 9, 26, 23, 22, tzinfo=UTC),
    True,
    "computed sundown",
)


class _Gate:
    def __init__(self) -> None:
        self.held: RestWindow | None = REST

    def hold(self) -> RestWindow | None:
        return self.held


class _Log:
    def __init__(self) -> None:
        self.events: list[tuple[str, dict[str, Any]]] = []

    def bind(self, **kwargs: Any) -> "_Log":
        return self

    def debug(self, event: str, **kwargs: Any) -> None: ...

    def info(self, event: str, **kwargs: Any) -> None:
        self.events.append((event, kwargs))

    def warning(self, event: str, **kwargs: Any) -> None: ...

    def error(self, event: str, **kwargs: Any) -> None: ...


class _Handler:
    async def handle(self, job: Any) -> Queue.Outcome:
        return Success()


async def test_a_resting_worker_claims_nothing_and_resumes_after_the_window() -> None:
    job = make_job(PROJECT_ID)
    jobs = FakeJobRepository([job])
    gate = _Gate()
    log = _Log()
    loop = WorkerLoop(
        jobs=jobs,
        gates=FakeHumanGateRepository(),
        handler=_Handler(),
        owner="w1",
        logger=log,
        sabbath=gate,
    )

    assert await loop.run_once(PROJECT_ID) is False
    assert await loop.run_once(PROJECT_ID) is False
    record = await jobs.get(job.id)
    assert record is not None and record.state is JobState.READY
    assert [event for event, _ in log.events] == ["sabbath.resting"]
    assert log.events[0][1]["resumes"] == REST.resumes.isoformat()

    gate.held = None
    assert await loop.run_once(PROJECT_ID) is True
    assert [event for event, _ in log.events] == ["sabbath.resting", "sabbath.ended"]
    record = await jobs.get(job.id)
    assert record is not None and record.state is JobState.SUCCEEDED
    assert await loop.run_once(PROJECT_ID) is False
    assert len(log.events) == 2


class _StoppedMidJob:
    async def handle(self, job: Any) -> Queue.Outcome:
        raise asyncio.CancelledError


@pytest.mark.parametrize("reachable", [True, False])
async def test_a_stopped_worker_releases_its_job_without_spending_an_attempt(
    reachable: bool,
) -> None:
    """Ctrl-C used to leave the job leased for hours. A queue that cannot be reached
    leaves the lease to expire, and the cancellation still propagates."""

    class _Unreachable(FakeJobRepository):
        async def defer(self, *args: Any, **kwargs: Any) -> bool:
            raise ConnectionError("gone")

    job = make_job(PROJECT_ID)
    jobs = FakeJobRepository([job]) if reachable else _Unreachable([job])
    loop = WorkerLoop(
        jobs=jobs, gates=FakeHumanGateRepository(), handler=_StoppedMidJob(), owner="w1"
    )

    with pytest.raises(asyncio.CancelledError):
        await loop.run_once(PROJECT_ID)

    record = await jobs.get(job.id)
    assert record is not None
    assert record.state is (JobState.READY if reachable else JobState.LEASED)
    assert record.attempts == (0 if reachable else 1)


class _NothingCanTakeIt:
    async def handle(self, job: Any) -> Queue.Outcome:
        raise NoUsableEngine("claudeloop: its login check failed")


async def test_a_job_no_engine_can_take_parks_at_a_gate_with_the_reason() -> None:
    job = make_job(PROJECT_ID)
    jobs = FakeJobRepository([job])
    gates = FakeHumanGateRepository()
    loop = WorkerLoop(jobs=jobs, gates=gates, handler=_NothingCanTakeIt(), owner="w1")

    assert await loop.run_once(PROJECT_ID) is True

    (gate,) = await gates.open_for_project(PROJECT_ID)
    assert gate.kind == Job.NO_USABLE_ENGINE_GATE_KIND
    assert "its login check failed" in gate.prompt
    record = await jobs.get(job.id)
    assert record is not None and record.state is JobState.AWAITING_HUMAN


class _ReplyNobodyCanRead:
    async def handle(self, job: Any) -> Queue.Outcome:
        raise ModelReplyUnreadable("both replies are kept: /a and /b")


async def test_an_unreadable_reply_parks_instead_of_spending_attempts() -> None:
    job = make_job(PROJECT_ID)
    jobs = FakeJobRepository([job])
    gates = FakeHumanGateRepository()
    loop = WorkerLoop(jobs=jobs, gates=gates, handler=_ReplyNobodyCanRead(), owner="w1")

    assert await loop.run_once(PROJECT_ID) is True

    (gate,) = await gates.open_for_project(PROJECT_ID)
    assert gate.kind == Job.UNREADABLE_REPLY_GATE_KIND
    assert "/a and /b" in gate.prompt and gate.options == Defect.DEFECT_OPTIONS
    record = await jobs.get(job.id)
    assert record is not None and record.state is JobState.AWAITING_HUMAN
    assert record.last_error == {
        "class": "engine",
        "detail": "both replies are kept: /a and /b",
    }
    policy = DefectAnswerPolicy()
    assert policy.abandons(gate.kind, {"choice": "abandon"})
    assert not policy.abandons(gate.kind, {"choice": "requeue"})
