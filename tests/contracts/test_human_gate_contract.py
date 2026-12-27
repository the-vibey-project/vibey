# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Contract: FakeHumanGateRepository behaves like PostgresHumanGateRepository."""

from collections.abc import Callable
from datetime import timedelta
from uuid import UUID, uuid4

import pytest

from tests.contracts.conftest import NewProject
from tests.fakes.queue import FakeHumanGateRepository, FakeJobRepository, InMemoryQueueStore
from tests.fakes.system import FakeClock
from tests.infrastructure.db.migrated_database import MigratedDatabase
from vibey.application.engine.contracts.enqueue_request import EnqueueRequest
from vibey.application.engine.contracts.human_gate_request import HumanGateRequest
from vibey.domain.engine.models.gate_already_answered import GateAlreadyAnswered
from vibey.domain.engine.models.job_state import JobState
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.unknown_gate import UnknownGate
from vibey.domain.engine.services.job import Job
from vibey.infrastructure.engine.repositories.postgres_human_gate_repository import (
    PostgresHumanGateRepository,
)
from vibey.infrastructure.engine.repositories.postgres_job_repository import (
    PostgresJobRepository,
)


class Desk:
    """The gates and the queue over one store, and a way to let time pass in it."""

    def __init__(self, gates: object, jobs: object, tick: Callable[[], object]) -> None:
        self.gates = gates
        self.jobs = jobs
        self.tick = tick

    async def parked_job(self, project_id: UUID) -> UUID:
        request = EnqueueRequest(
            project_id=project_id,
            cycle=1,
            phase=Phase.BUILD,
            kind="build.implement",
            work_item_id=None,
            payload={},
            requirement={},
            idempotency_key=str(uuid4()),
            max_attempts=3,
        )
        job = await self.jobs.enqueue(request)  # type: ignore[attr-defined]
        await self.jobs.claim(project_id, owner="w", lease=timedelta(minutes=5))  # type: ignore[attr-defined]
        assert await self.jobs.park(job.id, owner="w")  # type: ignore[attr-defined]
        return UUID(str(job.id))

    async def state(self, job_id: UUID) -> JobState:
        job = await self.jobs.get(job_id)  # type: ignore[attr-defined]
        return JobState(job.state)

    async def ask(self, project_id: UUID, job_id: UUID | None, kind: str = "question") -> object:
        self.tick()
        request = HumanGateRequest(kind=kind, prompt="which?", options=("a", "b"))
        return await self.gates.raise_gate(project_id, job_id, request)  # type: ignore[attr-defined]


@pytest.fixture
def desk(database: MigratedDatabase | None) -> Desk:
    if database is None:
        clock = FakeClock()
        store = InMemoryQueueStore(clock=clock)
        return Desk(
            FakeHumanGateRepository(store=store),
            FakeJobRepository(store=store),
            lambda: clock.advance(timedelta(seconds=1)),
        )
    return Desk(
        PostgresHumanGateRepository(database), PostgresJobRepository(database), lambda: None
    )


async def test_a_raised_gate_reads_back_open(desk: Desk, new_project: NewProject) -> None:
    project = await new_project()

    gate = await desk.ask(project, None)

    assert await desk.gates.get(gate.gate_id) == gate
    assert await desk.gates.get(uuid4()) is None
    assert (gate.kind, gate.prompt, tuple(gate.options)) == ("question", "which?", ("a", "b"))
    assert (gate.answer, gate.answered_at, gate.answered_by) == (None, None, None)


async def test_open_gates_are_listed_oldest_first(desk: Desk, new_project: NewProject) -> None:
    project, other = await new_project(), await new_project()
    first = await desk.ask(project, None)
    second = await desk.ask(project, None)
    elsewhere = await desk.ask(other, None)

    assert await desk.gates.open_for_project(project) == (first, second)
    assert await desk.gates.open_all() == (first, second, elsewhere)

    await desk.gates.answer(first.gate_id, answer={"choice": "a"}, answered_by="op")

    assert await desk.gates.open_for_project(project) == (second,)


async def test_latest_for_job_is_the_newest_and_skips_queue_gates(
    desk: Desk, new_project: NewProject
) -> None:
    project = await new_project()
    job = await desk.parked_job(project)
    await desk.ask(project, job)
    newest = await desk.ask(project, job)
    queue_gate = await desk.ask(project, job, sorted(Job.QUEUE_GATE_KINDS)[0])

    assert await desk.gates.latest_for_job(job) == newest
    assert await desk.gates.latest_for_job(job, include_queue_gates=True) == queue_gate
    assert await desk.gates.latest_for_job(uuid4()) is None


async def test_an_answer_re_readies_the_parked_job(desk: Desk, new_project: NewProject) -> None:
    project = await new_project()
    job = await desk.parked_job(project)
    gate = await desk.ask(project, job)

    answered = await desk.gates.answer(gate.gate_id, answer={"choice": "a"}, answered_by="op")

    assert (answered.answer, answered.answered_by) == ({"choice": "a"}, "op")
    assert answered.answered_at is not None
    assert await desk.state(job) is JobState.READY


async def test_abandoning_a_defect_cancels_the_job(desk: Desk, new_project: NewProject) -> None:
    project = await new_project()
    job = await desk.parked_job(project)
    gate = await desk.ask(project, job, Job.DEFECT_GATE_KIND)

    await desk.gates.answer(gate.gate_id, answer={"choice": "abandon"}, answered_by="op")

    assert await desk.state(job) is JobState.CANCELLED


async def test_an_unknown_gate_is_a_lookup_error(desk: Desk) -> None:
    with pytest.raises(UnknownGate):
        await desk.gates.answer(uuid4(), answer={}, answered_by="op")
    assert issubclass(UnknownGate, LookupError)


async def test_the_same_request_again_is_a_replay_and_anything_else_is_refused(
    desk: Desk, new_project: NewProject
) -> None:
    gate = await desk.ask(await new_project(), None)

    async def answer(value: object, request_id: str = "r1") -> object:
        return await desk.gates.answer_once(
            gate.gate_id,
            answer={"v": value},
            answered_by="op",
            account=None,
            request_id=request_id,
        )

    first = await answer((1, 2))
    replay = await answer([1, 2])

    # Stored as JSON has it: the tuple is a list, and the list is the same answer.
    assert (first.replayed, first.record.answer) == (False, {"v": [1, 2]})
    assert (replay.replayed, replay.record) == (True, first.record)
    with pytest.raises(GateAlreadyAnswered):
        await answer([1, 2], request_id="r2")
    # `True == 1` in Python; as documents they are two different answers.
    with pytest.raises(GateAlreadyAnswered):
        await answer([True, 2])
