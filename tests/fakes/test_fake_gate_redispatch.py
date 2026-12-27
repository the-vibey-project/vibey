# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""An answered gate starts a new dispatch episode for the job it re-readies (#362)."""

from datetime import timedelta
from uuid import uuid4

from tests.fakes.dispatch_records import FakeDispatchingJobRecords, FakeDispatchOutboxWriter
from tests.fakes.queue import FakeHumanGateRepository
from vibey.application.engine.contracts.enqueue_request import EnqueueRequest
from vibey.application.engine.contracts.human_gate_request import HumanGateRequest
from vibey.domain.engine.models.job_state import JobState
from vibey.domain.engine.models.phase import Phase

LEASE = timedelta(seconds=30)


async def _parked():  # type: ignore[no-untyped-def]
    writer = FakeDispatchOutboxWriter()
    records = FakeDispatchingJobRecords(writer=writer)
    gates = FakeHumanGateRepository(store=records.store, dispatch_records=records)
    project = uuid4()
    job = await records.enqueue(
        EnqueueRequest(
            project_id=project,
            cycle=1,
            phase=Phase.BUILD,
            kind="build.implement",
            idempotency_key="a",
            payload={},
        )
    )
    assert await records.claim(project, owner="w1", lease=LEASE) is not None
    assert await records.park(job.id, owner="w1")
    gate = await gates.raise_gate(project, job.id, HumanGateRequest(kind="question", prompt="?"))
    return writer, records, gates, job, gate


async def test_an_answer_redispatches_the_job() -> None:
    writer, _, gates, job, gate = await _parked()

    await gates.answer(gate.gate_id, answer={"text": "go"}, answered_by="operator")

    assert [(d.job_id, d.dispatch_seq) for d in writer.written] == [(job.id, 1), (job.id, 2)]


async def test_an_answer_for_a_job_that_moved_on_dispatches_nothing() -> None:
    writer, records, gates, job, gate = await _parked()
    records.store.jobs.pop(job.id)

    await gates.answer(gate.gate_id, answer={"text": "go"}, answered_by="operator")

    assert len(writer.written) == 1
    assert all(j.state is not JobState.READY for j in records.store.jobs.values())
