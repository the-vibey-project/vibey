# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""ETERNITY in the worker (#1178): a held lane claims nothing and is given back after a job."""

from typing import Any
from uuid import uuid4

import pytest

from tests.application.fakes import FakeHumanGateRepository, FakeJobRepository, make_job
from tests.application.test_worker_sabbath import _Handler, _Log
from tests.fakes.eternity_recorder import InMemoryEternityRecorder
from vibey.application.engine.services.worker_loop import WorkerLoop
from vibey.domain.engine.models.eternity_hold import EternityHold
from vibey.domain.engine.models.job_state import JobState

PROJECT_ID = uuid4()


class _Lane:
    def __init__(self) -> None:
        self.hold: EternityHold | None = None
        self.released: list[bool] = []

    def admit(self) -> EternityHold | None:
        return self.hold

    def release(self, *, worked: bool) -> None:
        self.released.append(worked)


def _loop(jobs: Any, lane: _Lane, log: _Log) -> WorkerLoop:
    return WorkerLoop(
        jobs=jobs,
        gates=FakeHumanGateRepository(),
        handler=_Handler(),
        owner="w1",
        logger=log,
        eternity=lane,
    )


async def test_a_held_lane_claims_nothing_and_says_each_cause_once() -> None:
    job = make_job(PROJECT_ID)
    jobs = FakeJobRepository([job])
    lane, log = _Lane(), _Log()
    loop = _loop(jobs, lane, log)

    lane.hold = EternityHold("rest", "resting for 10s")
    assert await loop.run_once(PROJECT_ID) is False
    lane.hold = EternityHold("rest", "resting for 5s")
    assert await loop.run_once(PROJECT_ID) is False
    lane.hold = EternityHold("host", "backing off")
    assert await loop.run_once(PROJECT_ID) is False
    record = await jobs.get(job.id)
    assert record is not None and record.state is JobState.READY
    assert [kwargs["cause"] for _, kwargs in log.events] == ["rest", "host"]
    assert lane.released == []

    lane.hold = None
    assert await loop.run_once(PROJECT_ID) is True
    assert await loop.run_once(PROJECT_ID) is False
    assert lane.released == [True, False]


async def test_the_lane_is_given_back_when_the_claim_fails() -> None:
    class _Broken(FakeJobRepository):
        async def claim(self, *args: Any, **kwargs: Any) -> Any:
            raise RuntimeError("database gone")

    lane = _Lane()
    with pytest.raises(RuntimeError):
        await _loop(_Broken([]), lane, _Log()).run_once(PROJECT_ID)
    assert lane.released == [False]


async def test_each_back_off_is_recorded_and_a_rest_is_not() -> None:
    lane, recorder = _Lane(), InMemoryEternityRecorder()
    loop = WorkerLoop(
        jobs=FakeJobRepository([]),
        gates=FakeHumanGateRepository(),
        handler=_Handler(),
        owner="w1",
        logger=_Log(),
        eternity=lane,
        eternity_recorder=recorder,
    )

    for cause, detail in (("host", "first"), ("rest", "resting"), ("host", "again")):
        lane.hold = EternityHold(cause, detail)
        await loop.run_once(PROJECT_ID)

    assert recorder.recorded == [(PROJECT_ID, "first", "w1"), (PROJECT_ID, "again", "w1")]
