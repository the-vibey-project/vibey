# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A saturated loop queue is busy, not out of capacity (#586), and a run knows its job."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID, uuid4

from tests.application.fakes import (
    FakeHumanGateRepository,
    FakeJobRepository,
    handle_leased,
    make_job,
)
from tests.fakes.build import InMemoryWorktrees, RecordingProvisioner
from tests.fakes.engines import FakeEngineHealthRepository
from tests.fakes.ledger import LedgerViews
from tests.fakes.ledger_repository import InMemoryLedgerRepository
from tests.fakes.observability import RecordingLogger
from vibey.application.engine.contracts.run_spec import RunSpec
from vibey.application.engine.models.capacity_deferred import CapacityDeferred
from vibey.application.engine.models.engine_queue_saturated import EngineQueueSaturated
from vibey.application.engine.services.build_implement_handler import BuildImplementHandler
from vibey.application.engine.services.engine_health_service import EngineHealthService
from vibey.application.engine.services.rotation_recording_handler import RotationRecordingHandler
from vibey.application.engine.services.worker_loop import WorkerLoop
from vibey.domain.engine.models.effort import Effort
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.isolation_level import IsolationLevel
from vibey.domain.engine.models.job_state import JobState
from vibey.infrastructure.engine.services.claudeloop_local_descriptors import (
    ClaudeloopLocalDescriptors,
)
from vibey.infrastructure.engine.services.scripted_engine import ScriptedEngine

PROJECT_ID = UUID(int=586)
RETRY_AT = datetime(2026, 12, 26, 12, 0, tzinfo=UTC)
DETAIL = "no sovereignloop router answered within 30s"


class FixedClock:
    def now(self) -> datetime:
        return RETRY_AT - timedelta(seconds=30)


class _SpecCapturingEngine(ScriptedEngine):
    spec: RunSpec | None = None

    async def start(self, spec):  # type: ignore[no-untyped-def]
        self.spec = spec
        return await super().start(spec)


class _RaisingHandler:
    def __init__(self, error: Exception) -> None:
        self._error = error

    async def handle(self, job):  # type: ignore[no-untyped-def]
        raise self._error


def test_a_run_spec_defaults_to_no_job_identity(tmp_path: Path) -> None:
    run_id = uuid4()
    bare = RunSpec(run_id, tmp_path, "p", Effort.LOW, IsolationLevel.WORKTREE, "session")

    assert (bare.session_id, bare.supersede_key, bare.attempt) == ("session", None, 0)
    fenced = replace(bare, supersede_key="k", attempt=3)
    assert (fenced.supersede_key, fenced.attempt) == ("k", 3)


async def test_the_implement_run_carries_its_job_identity(tmp_path: Path) -> None:
    engine = _SpecCapturingEngine(
        descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP, base_dir=tmp_path / "engine"
    )
    jobs = FakeJobRepository()
    handler = BuildImplementHandler(
        worktrees=InMemoryWorktrees(tmp_path),
        provisioner=RecordingProvisioner(),
        engine=engine,
        ledger=LedgerViews.build(InMemoryLedgerRepository(None)),
        jobs=jobs,
        clock=FixedClock(),
    )
    job = replace(
        make_job(uuid4()),
        kind="build.implement",
        work_item_id="item-1",
        attempts=2,
        payload={"title": "do the thing", "verification": {}},
    )
    jobs.seed_leased(job)

    await handle_leased(handler, job)

    assert engine.spec is not None
    assert (engine.spec.supersede_key, engine.spec.attempt) == (str(job.id), 2)


def test_a_saturated_queue_carries_its_retry_time_and_detail() -> None:
    saturated = EngineQueueSaturated(RETRY_AT, DETAIL)

    assert (saturated.retry_at, saturated.detail, str(saturated)) == (RETRY_AT, DETAIL, DETAIL)


async def _run_once(error: Exception) -> tuple[FakeJobRepository, UUID, RecordingLogger]:
    job = make_job(PROJECT_ID)
    jobs = FakeJobRepository([job])
    logger = RecordingLogger()
    loop = WorkerLoop(
        jobs=jobs,
        gates=FakeHumanGateRepository(),
        handler=_RaisingHandler(error),
        owner="w1",
        logger=logger,
    )
    await loop.run_once(PROJECT_ID)
    return jobs, job.id, logger


async def test_a_saturated_queue_defers_without_capacity_and_spends_no_attempt() -> None:
    jobs, job_id, logger = await _run_once(EngineQueueSaturated(RETRY_AT, DETAIL))

    record = await jobs.get(job_id)
    assert record is not None
    assert (record.state, record.attempts, record.run_after) == (JobState.READY, 0, RETRY_AT)
    (line,) = [line for line in logger.lines if line.event == "job.deferred"]
    assert (line.level, line.fields["capacity"]) == ("info", False)


async def test_a_capacity_defer_is_still_a_capacity_defer() -> None:
    _, _, logger = await _run_once(CapacityDeferred(RETRY_AT, "window"))

    (line,) = [line for line in logger.lines if line.event == "job.deferred"]
    assert (line.level, line.fields["capacity"]) == ("warning", True)


async def test_a_saturated_queue_opens_no_circuit() -> None:
    health = EngineHealthService(FakeEngineHealthRepository())
    handler = RotationRecordingHandler(
        inner=_RaisingHandler(EngineQueueSaturated(RETRY_AT, DETAIL)),
        health=health,
        project_id=PROJECT_ID,
        engine_id=EngineId.CLAUDELOOP,
    )
    job = make_job(PROJECT_ID)
    jobs = FakeJobRepository([job])
    loop = WorkerLoop(jobs=jobs, gates=FakeHumanGateRepository(), handler=handler, owner="w1")

    await loop.run_once(PROJECT_ID)

    assert await health.list_for_project(PROJECT_ID) == ()
