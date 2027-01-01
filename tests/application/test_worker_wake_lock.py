# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The worker holds the host awake for exactly as long as a handler runs."""

from datetime import timedelta
from uuid import uuid4

from tests.application.fakes import FakeHumanGateRepository, FakeJobRepository, make_job
from tests.fakes.build import RecordingWakeLock
from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.models.success import Success
from vibey.application.engine.services.worker_loop import WorkerLoop


async def test_the_lock_is_held_while_the_handler_runs_and_let_go_after() -> None:
    lock = RecordingWakeLock()
    seen: list[bool] = []
    job = make_job(uuid4())

    class Handler:
        async def handle(self, _: JobRecord) -> Success:
            seen.append(lock.holding)
            return Success({})

    worker = WorkerLoop(
        jobs=FakeJobRepository([job]),
        gates=FakeHumanGateRepository(),
        handler=Handler(),
        owner="w",
        lease=timedelta(minutes=1),
        wake_lock=lock,
    )

    assert await worker.run_once(job.project_id)
    assert seen == [True]
    assert (lock.holding, lock.times) == (False, 1)
