# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Engine failover, wired end to end (ADR-0070, ADR-0107).

Real Postgres, the real queue, ledger, health rows and failover store, ScriptedEngine
adapters for every engine, and a real subprocess for the probe. The composition is the one
`build_full_worker` runs (`ENGINE_FAILOVER_SEAMS`), assembled here around a scripted inner
handler so that a capacity rejection is deterministic and the clock is the test's own.

The story the first test tells: the paid engine is rejected on capacity, the ledger records
`EngineFailedOver`, the next job runs on the sovereign target at ULTRA, a probe of the paid
engine succeeds once its window has passed, `EngineHandedBack` is recorded and the paid engine
is selectable again. The second is ADR-0107's default: the target is not switched on, so
nothing is recorded and rotation behaves exactly as it did.
"""

import asyncio
import os
import sys
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID

import asyncpg
import pytest

from tests.db_roles import TestDatabaseRoles
from vibey.application.engine.contracts.enqueue_request import EnqueueRequest
from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.contracts.project_record import ProjectRecord
from vibey.application.engine.models.defer import Defer
from vibey.application.engine.models.engine_failover_wiring import EngineFailoverWiring
from vibey.application.engine.models.queue import Queue
from vibey.application.engine.services.engine_health_service import EngineHealthService
from vibey.application.engine.services.engine_selector import EngineSelector
from vibey.application.engine.services.rotation_recording_handler import RotationRecordingHandler
from vibey.application.engine.services.selecting_engine_provider import SelectingEngineProvider
from vibey.bootstrap.engine.models.app_resources import AppResources
from vibey.bootstrap.engine.services.bootstrap_support import BootstrapSupport
from vibey.domain.engine.models.effort import Effort
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.job_requirement import JobRequirement
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.services.job import Job
from vibey.infrastructure.engine.repositories.postgres_review_ledger import PostgresReviewLedger
from vibey.infrastructure.engine.services.claudeloop_local_descriptors import (
    ClaudeloopLocalDescriptors,
)
from vibey.infrastructure.engine.services.scripted_engine import ScriptedEngine

pytestmark = [pytest.mark.system, pytest.mark.integration]
ROLES = TestDatabaseRoles.from_environ(os.environ)
START = datetime.now(UTC)


@pytest.fixture(autouse=True)
def _an_empty_schema_the_application_role_runs_on(monkeypatch: pytest.MonkeyPatch) -> None:
    owner = os.environ["VIBEY_TEST_DATABASE_URL"]

    async def fresh() -> None:
        conn = await asyncpg.connect(owner)
        try:
            await conn.execute("DROP SCHEMA IF EXISTS public CASCADE")
            await conn.execute("CREATE SCHEMA public")
        finally:
            await conn.close()
        await ROLES.restore(owner, BootstrapSupport.migrations_dir())

    asyncio.run(fresh())
    monkeypatch.setenv("VIBEY_PG_URL", ROLES.app_dsn(owner))


class TestClock:
    """The one clock the failover, the health rows and the provider share."""

    __test__ = False

    def __init__(self) -> None:
        self.at = START

    def now(self) -> datetime:
        return self.at


class CapacityRejectedInner:
    """A handler whose engine is out of capacity until its window has passed."""

    def __init__(self, retry_at: datetime) -> None:
        self.retry_at = retry_at

    async def handle(self, job: JobRecord) -> Queue.Outcome:
        return Defer(self.retry_at, "capacity rejection", capacity=True)


@dataclass
class Rig:
    resources: AppResources
    project: ProjectRecord
    clock: TestClock
    health: EngineHealthService
    provider: SelectingEngineProvider
    wiring: EngineFailoverWiring
    adapters: dict[EngineId, ScriptedEngine]


def _probe_toml() -> str:
    python = sys.executable
    return (
        "[failover]\n"
        f'probe_argv = ["{python}", "-c", '
        "\"import json; print(json.dumps({'is_error': False, 'subtype': 'success'}))\"]\n"
    )


async def _rig(resources: AppResources, tmp_path: Path, engines: tuple[EngineId, ...]) -> Rig:
    (tmp_path / "vibey.toml").write_text("[failover]\nprobe_interval_seconds = 60\n")
    (tmp_path / "operator.toml").write_text(_probe_toml())
    project = await resources.projects.create("failover", tmp_path, max_cycles=3, config={})
    clock = TestClock()
    adapters = {
        engine_id: ScriptedEngine(
            descriptor=ClaudeloopLocalDescriptors.by_engine_id()[engine_id],
            base_dir=tmp_path / engine_id.value,
        )
        for engine_id in engines
    }
    health = EngineHealthService(resources.engine_health_repo, clock=clock)
    for engine_id, adapter in adapters.items():
        await health.update_from_preflight(
            project.project_id, engine_id, await adapter.preflight(), conformance_ok=True
        )
    selector = EngineSelector(
        health_service=health,
        cursor_repository=resources.rotation_cursors,
        descriptors=ClaudeloopLocalDescriptors.by_engine_id(),
    )
    wiring = BootstrapSupport.engine_failover_seams().compose(
        store=resources.failover_store,
        ledger=resources.ledger,
        gates=resources.gates,
        clock=clock,
        repo_root=tmp_path,
        operator_config=tmp_path / "operator.toml",
        probe_directory=tmp_path,
        pool=frozenset(adapters),
        logger=_Log(),  # type: ignore[arg-type]
        gate_notices=None,
        notification_config={},
    )
    provider = SelectingEngineProvider(
        selector=selector,
        health=health,
        adapters=adapters,
        jobs=resources.jobs,
        ledger=PostgresReviewLedger(resources.ledger, phase=Phase.BUILD),
        clock=clock,
        owner="e2e",
        failover=wiring.guard,
        failover_prober=wiring.prober,
    )
    return Rig(resources, project, clock, health, provider, wiring, adapters)


class _Log:
    def __init__(self) -> None:
        self.lines: list[tuple[str, dict[str, object]]] = []

    def info(self, event: str, **fields: object) -> None:
        self.lines.append((event, fields))

    def warning(self, event: str, **fields: object) -> None:
        self.lines.append((event, fields))


async def _claim(rig: Rig, item: str) -> JobRecord:
    pid = rig.project.project_id
    await rig.resources.jobs.enqueue(
        EnqueueRequest(
            project_id=pid,
            cycle=rig.project.cycle,
            phase=Phase.BUILD,
            kind="build.implement",
            idempotency_key=Job.idempotency_key(pid, rig.project.cycle, "build.implement", item),
            work_item_id=item,
            payload={"title": item, "base_ref": "HEAD"},
            requirement={"effort": "medium"},
        )
    )
    claimed = None
    for _ in range(5):
        claimed = await rig.resources.jobs.claim(pid, owner="e2e", lease=timedelta(minutes=5))
        if claimed is not None and claimed.work_item_id == item:
            return claimed
    raise AssertionError(f"{item} was never claimable")


async def _kinds(rig: Rig) -> list[EventKind]:
    events = await rig.resources.ledger.all_for_project(rig.project.project_id)
    # The failover's own record: every selection writes `EngineSelected`, and every health
    # transition `EngineHealthChanged`, beside it.
    beside = {EventKind.ENGINE_SELECTED, EventKind.ENGINE_HEALTH_CHANGED}
    return [
        event.kind
        for event in events
        if event.kind.name.startswith("ENGINE_") and event.kind not in beside
    ]


async def _reject_paid(rig: Rig, job: JobRecord, window: timedelta) -> Queue.Outcome:
    assert rig.wiring.coordinator is not None
    handler = RotationRecordingHandler(
        inner=CapacityRejectedInner(rig.clock.now() + window),
        health=rig.health,
        project_id=rig.project.project_id,
        engine_id=EngineId.CLAUDELOOP,
        failover=rig.wiring.coordinator,
    )
    return await handler.handle(job)


async def _assigned(rig: Rig, job: UUID) -> EngineId | None:
    record = await rig.resources.jobs.get(job)
    assert record is not None
    return None if record.assigned_engine is None else EngineId(record.assigned_engine)


async def test_a_paid_capacity_rejection_fails_over_to_the_sovereign_engine_and_hands_back(
    tmp_path: Path,
) -> None:
    engines = (EngineId.CLAUDELOOP, EngineId.CODEXLOOP, EngineId.GPTOSSLOOP)
    async with BootstrapSupport.build_app() as resources:
        rig = await _rig(resources, tmp_path, engines)
        first = await _claim(rig, "item-1")

        outcome = await _reject_paid(rig, first, timedelta(seconds=2))

        # The job is still deferred, as capacity always was; the failover is on the ledger.
        assert isinstance(outcome, Defer) and outcome.capacity is True
        assert await _kinds(rig) == [EventKind.ENGINE_FAILED_OVER]
        status = await rig.wiring.guard.restriction(rig.project.project_id)  # type: ignore[union-attr]
        assert status is not None and status.target is EngineId.GPTOSSLOOP

        # The next job runs on the target, whatever rotation would have chosen.
        second = await _claim(rig, "item-2")
        await rig.provider.select_for(second)
        assert await _assigned(rig, second.id) is EngineId.GPTOSSLOOP
        assert await _kinds(rig) == [EventKind.ENGINE_FAILED_OVER]  # not due: nothing probed yet

        # Once the window has passed the paid engine is probed, and a good probe hands back.
        rig.clock.at = START + timedelta(hours=2)
        third = await _claim(rig, "item-3")
        await rig.provider.select_for(third)
        assert await _kinds(rig) == [
            EventKind.ENGINE_FAILED_OVER,
            EventKind.ENGINE_PROBED,
            EventKind.ENGINE_HANDED_BACK,
        ]
        assert await rig.wiring.guard.restriction(rig.project.project_id) is None  # type: ignore[union-attr]

        # The paid engine's own circuit recovers through the health sweep, as ever; the handback
        # only stops confining selection. Once it has, the paid engine is selectable again. (With
        # the sovereign engine switched on, rotation still prefers it first under 8.a, so the
        # paid engine is asked for by itself here rather than waited for in the rotation.)
        paid = rig.adapters[EngineId.CLAUDELOOP]
        await rig.health.update_from_preflight(
            rig.project.project_id, EngineId.CLAUDELOOP, await paid.preflight(), conformance_ok=True
        )
        selector = EngineSelector(
            health_service=rig.health,
            cursor_repository=resources.rotation_cursors,
            descriptors=ClaudeloopLocalDescriptors.by_engine_id(),
        )
        await asyncio.sleep(2.5)  # the selector reads the real clock; the 2 s window must pass
        chosen, _ = await selector.select_engine(
            rig.project.project_id,
            JobRequirement(effort=Effort.LOW),
            allow_list=frozenset({EngineId.CLAUDELOOP}),
        )
        assert chosen is EngineId.CLAUDELOOP


async def test_with_the_sovereign_engine_switched_off_nothing_is_recorded_and_rotation_is_unchanged(
    tmp_path: Path,
) -> None:
    async with BootstrapSupport.build_app() as resources:
        rig = await _rig(resources, tmp_path, (EngineId.CLAUDELOOP, EngineId.CODEXLOOP))
        first = await _claim(rig, "item-1")

        outcome = await _reject_paid(rig, first, timedelta(hours=1))

        assert isinstance(outcome, Defer)
        assert await _kinds(rig) == []  # no EngineFailedOver, and so no runner to start (12.d)
        second = await _claim(rig, "item-2")
        await rig.provider.select_for(second)
        assert await _assigned(rig, second.id) is EngineId.CODEXLOOP  # the open circuit rotates
