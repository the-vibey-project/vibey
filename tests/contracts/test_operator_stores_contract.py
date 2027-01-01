# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The stores behind `build_app` answer the same in memory as on PostgreSQL (#425).

Each scenario opens one `Persistence` from a resources factory, `[memory, postgres]`, so a
fake that drifts from its adapter fails here.
"""

import os
from collections.abc import AsyncIterator, Callable
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

import pytest
import pytest_asyncio

from tests.db_roles import TestDatabaseRoles
from tests.fakes.app import InMemoryResourcesFactory
from tests.fakes.observability import RecordingNotificationSink
from tests.fakes.system import FakeClock
from tests.infrastructure.db.migrated_database import MigratedDatabase
from vibey.application.engine.contracts.enqueue_request import EnqueueRequest
from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.contracts.project_record import ProjectRecord
from vibey.bootstrap.engine.models.persistence import Persistence
from vibey.bootstrap.engine.services.postgres_resources_factory import PostgresResourcesFactory
from vibey.domain.engine.contracts.cap_request import CapRequest
from vibey.domain.engine.models.acp_session_limit_reached import AcpSessionLimitReached
from vibey.domain.engine.models.cap_field import CapField
from vibey.domain.engine.models.checkout_held import CheckoutHeld
from vibey.domain.engine.models.config_refresh_refused import ConfigRefreshRefused
from vibey.domain.engine.models.deployment_start_refused import DeploymentStartRefused
from vibey.domain.engine.models.design_skip_refused import DesignSkipRefused
from vibey.domain.engine.models.direct_build import DirectBuild
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.job_state import JobState
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.priority_context import PriorityContext
from vibey.domain.engine.models.reap_action import ReapAction
from vibey.domain.engine.models.reap_condition import ReapCondition
from vibey.domain.engine.models.reap_source import ReapSource
from vibey.domain.engine.models.reap_thresholds import ReapThresholds
from vibey.domain.engine.models.session_event_conflict import SessionEventConflict
from vibey.domain.engine.models.unknown_project import UnknownProject
from vibey.domain.engine.models.web_tool_unavailable import WebToolUnavailable
from vibey.domain.engine.services.dead_letter import DeadLetter
from vibey.domain.engine.services.failure_signature import FailureSignature
from vibey.domain.engine.services.gate_notice import GateNotice
from vibey.domain.engine.services.reap_verdict import ReapVerdict
from vibey.infrastructure.engine.services.telemetry_metrics import TelemetryMetrics


@pytest.fixture
def memory_clock() -> FakeClock:
    return FakeClock()


@pytest.fixture
def tick(database: MigratedDatabase | None, memory_clock: FakeClock) -> Callable[[], None]:
    """Lets time pass: PostgreSQL's `now()` moves by itself, the fakes' clock is told to."""

    def pass_time() -> None:
        if database is None:
            memory_clock.advance(timedelta(seconds=1))

    return pass_time


@pytest_asyncio.fixture
async def stores(
    database: MigratedDatabase | None, database_url: str, memory_clock: FakeClock
) -> AsyncIterator[Persistence]:
    if database is None:
        factory = InMemoryResourcesFactory(memory_clock)
        url = "memory://"
    else:
        factory = PostgresResourcesFactory(database_url=lambda: database_url)
        url = TestDatabaseRoles.from_environ(os.environ).app_dsn(database_url)
    async with factory.open(
        url,
        notifications=RecordingNotificationSink(),
        telemetry=TelemetryMetrics(),
        reap_thresholds=ReapThresholds(),
    ) as persistence:
        yield persistence


async def _project(stores: Persistence, tmp_path: Path) -> ProjectRecord:
    return await stores.projects.create("demo", tmp_path, max_cycles=3, config={})


async def _enqueue(stores: Persistence, project: ProjectRecord, key: str) -> JobRecord:
    return await stores.jobs.enqueue(
        EnqueueRequest(
            project_id=project.project_id,
            cycle=1,
            phase=Phase.INTAKE,
            kind="intake",
            idempotency_key=key,
        )
    )


async def _leased(
    stores: Persistence, tmp_path: Path, *, lease: timedelta = timedelta(minutes=1)
) -> tuple[ProjectRecord, JobRecord]:
    project = await _project(stores, tmp_path)
    await _enqueue(stores, project, "k")
    job = await stores.jobs.claim(project.project_id, owner="w", lease=lease)
    assert job is not None
    return project, job


async def _kinds(stores: Persistence, project: ProjectRecord) -> list[EventKind]:
    return [e.kind for e in await stores.ledger.all_for_project(project.project_id)]


async def test_a_bump_reorders_the_queue_and_is_recorded(
    stores: Persistence, tmp_path: Path, tick: Callable[[], None]
) -> None:
    project, job = await _leased(stores, tmp_path)
    await _enqueue(stores, project, "middle")
    later = await _enqueue(stores, project, "later")
    context = PriorityContext(
        project_id=project.project_id,
        cycle=1,
        phase=Phase.INTAKE,
        requested_by="adam",
    )
    tick()
    change = await stores.job_priorities.bump(later.id, context=context, at=datetime.now(UTC))

    listed = await stores.job_priorities.queue(project.project_id)
    assert [m.job_id for m in change.moved] == [later.id]
    assert [entry.job.id for entry in listed][:2] == [job.id, later.id]
    bumped = await stores.jobs.get(later.id)
    assert bumped is not None and bumped.updated_at > later.updated_at
    tick()
    undone = await stores.job_priorities.unbump(later.id, context=context, at=datetime.now(UTC))
    assert [m.job_id for m in undone.moved] == [later.id]
    unbumped = await stores.jobs.get(later.id)
    assert unbumped is not None and unbumped.updated_at > bumped.updated_at
    priority = (EventKind.JOB_PRIORITY_BUMPED, EventKind.JOB_PRIORITY_UNBUMPED)
    assert [k for k in await _kinds(stores, project) if k in priority] == list(priority)


async def test_abandoning_cancels_the_jobs_and_records_the_move(
    stores: Persistence, tmp_path: Path, tick: Callable[[], None]
) -> None:
    project, job = await _leased(stores, tmp_path)
    preview = await stores.abandonments.preview(project.project_id)
    said = {"reason": "done", "by": "adam", "account": "adam"}
    tick()
    report = await stores.abandonments.abandon(project.project_id, **said)

    assert not preview.written and report.written
    held = await stores.jobs.get(job.id)
    assert held is not None and held.state is JobState.CANCELLED
    assert held.updated_at > job.updated_at
    assert not (await stores.abandonments.abandon(project.project_id, **said)).written


async def test_caps_are_set_and_cleared_on_the_project(
    stores: Persistence, tmp_path: Path, tick: Callable[[], None]
) -> None:
    project = await _project(stores, tmp_path)
    said = {"by": "adam", "account": "adam", "at": datetime.now(UTC)}
    field = CapField.MAX_CYCLE_TURNS
    tick()
    await stores.budgets.apply(project.project_id, CapRequest(set_to={field: 4}), **said)
    held = await stores.projects.get(project.project_id)
    assert held is not None and held.config[field.value] == 4
    assert held.updated_at > project.updated_at

    cleared = CapRequest(set_to={}, clear=frozenset({field}))
    outcome = await stores.budgets.apply(project.project_id, cleared, **said)
    assert field.value not in outcome.project.config
    again = await stores.budgets.apply(project.project_id, cleared, **said)
    assert again.changes == ()


async def test_notices_and_failures_are_recorded_once(stores: Persistence, tmp_path: Path) -> None:
    project, job = await _leased(stores, tmp_path)
    notice = GateNotice(
        project_id=project.project_id, gate_id=uuid4(), gate_kind="question", job_id=None, notice=1
    )
    assert await stores.gate_notice_store.record(notice)
    assert not await stores.gate_notice_store.record(notice)
    assert await stores.gate_notice_store.recorded(project.project_id) == {
        notice.gate_id: frozenset({1})
    }

    signature = FailureSignature(failure_class="X", digest="d", excerpt="e")
    await stores.job_failures.record(job, signature, detail="boom")
    assert await stores.job_failures.recent(job, limit=5) == (signature,)


async def test_ultra_and_failover_records_reach_the_ledger(
    stores: Persistence, tmp_path: Path
) -> None:
    project = await _project(stores, tmp_path)
    for store, kind in (
        (stores.ultra_controls, EventKind.ULTRA_STARTED),
        (stores.failover_store, EventKind.ENGINE_FAILED_OVER),
    ):
        await store.record(project.project_id, kind, {}, at=datetime.now(UTC))
        assert (await _kinds(stores, project))[-1] is kind
        with pytest.raises(ValueError, match="is not"):
            await store.record(
                project.project_id, EventKind.GATE_NOTIFIED, {}, at=datetime.now(UTC)
            )


async def test_dispatch_measures_the_shared_queue_and_ledger(
    stores: Persistence, tmp_path: Path
) -> None:
    project, job = await _leased(stores, tmp_path)
    store = stores.engine_dispatch_store
    await stores.jobs.assign_engine(job.id, owner="w", engine_id=EngineId.CLAUDELOOP)
    now = datetime.now(UTC)
    long_ago = now - timedelta(days=1)

    assert await store.in_flight(excluding=uuid4()) == {EngineId.CLAUDELOOP: 1}
    assert await store.record_slot_wait(job, payload={"attempt": 1}, at=now) == now
    assert await store.record_slot_wait(job, payload={"attempt": 1}, at=long_ago) == now

    async def reserve() -> bool:
        return await store.reserve_overflow(
            job, engine_id=EngineId.CLAUDELOOP, payload={}, cap=1, since=long_ago, at=now
        )

    assert await reserve()
    assert not await reserve()
    assert await store.latest_measurement(project.project_id) is None
    await store.record_measurement(project.project_id, payload={"n": 1}, at=now)
    assert await store.latest_measurement(project.project_id) == {"n": 1}
    sessions = await store.local_sessions(
        project.project_id, [EngineId.CODEXLOOP], since=long_ago, until=now
    )
    assert sessions == ()


async def test_the_reaper_requeues_an_expired_lease(
    stores: Persistence, tmp_path: Path, tick: Callable[[], None]
) -> None:
    project, job = await _leased(stores, tmp_path, lease=timedelta(hours=-24))
    assert [v.subject for v in await stores.queue_reap_store.preview_leases()] == [str(job.id)]
    tick()
    reaped = await stores.queue_reap_store.reap_leases()

    held = await stores.jobs.get(job.id)
    assert [v.subject for v in reaped] == [str(job.id)]
    assert held is not None and held.state is JobState.READY
    assert held.updated_at > job.updated_at
    assert EventKind.QUEUE_REAPED in await _kinds(stores, project)
    assert [p for p, _ in await stores.queue_reap_store.ready_depths()] == [project.project_id]


async def test_a_dead_letter_is_parked_once_and_a_sighting_cleared(
    stores: Persistence, tmp_path: Path
) -> None:
    project = await _project(stores, tmp_path)
    store = stores.queue_reap_store
    item = DeadLetter(queue="q.dead", origin_queue="q", reason="rejected", body="not json")
    verdict = ReapVerdict(
        subject="i",
        queue="q",
        condition=ReapCondition.STALE_READY,
        measured=2.0,
        threshold=1.0,
        unit="seconds",
        action=ReapAction.SURFACE,
        source=ReapSource.BROKER,
    )
    parked = replace(verdict, action=ReapAction.PARK)
    assert await store.park_dead_letter(project.project_id, item, parked, origin_owned=True)
    assert not await store.park_dead_letter(project.project_id, item, parked, origin_owned=True)
    assert await store.parked_count("q.dead") == 1
    assert await store.record_sighting(project.project_id, verdict)
    assert not await store.record_sighting(project.project_id, verdict)
    assert len(await store.open_sightings()) == 1
    assert await store.record_cleared(project.project_id, verdict)
    assert not await store.record_cleared(project.project_id, verdict)


async def test_acp_events_are_kept_once_and_bounded(stores: Persistence) -> None:
    store = stores.acp_session_repository
    assert await store.create("s", "/w", "me", limit=1)
    assert not await store.create("t", "/w", "me", limit=1)
    assert await store.append("s", 1, "title", {"title": "Hi"}, limit=1)
    assert await store.append("s", 1, "title", {"title": "Hi"}, limit=1)
    assert (await store.summary("s")).title == {"title": "Hi"}
    assert [r.title for r in await store.list("me", cwd=None, cursor=None, limit=5)] == ["Hi"]
    assert await store.owner("s") == ("me", "/w")
    assert len(await store.events_after("s", 0, 5)) == 1
    with pytest.raises(SessionEventConflict):
        await store.append("s", 1, "title", {"title": "Other"}, limit=1)
    with pytest.raises(AcpSessionLimitReached):
        await store.append("s", 2, "title", {}, limit=1)


async def test_web_use_and_pairing_are_recorded_under_projects(
    stores: Persistence, tmp_path: Path
) -> None:
    now = datetime.now(UTC)
    with pytest.raises(WebToolUnavailable):
        await stores.web_audit.ready(None)
    project = await _project(stores, tmp_path)
    await stores.web_audit.ready(project.project_id)
    assert await stores.web_audit.record(EventKind.WEB_SEARCHED, {}, now, None) == 1
    assert await stores.pairing_ledger.record(EventKind.HUB_DEVICE_PAIRED, {}, now) == 1
    with pytest.raises(UnknownProject):
        await stores.web_audit.ready(uuid4())


DECLARED = {"gates": {"test_command": "uv run pytest"}}


async def _mid_build(stores: Persistence, tmp_path: Path) -> ProjectRecord:
    project = await stores.projects.create("demo", tmp_path, max_cycles=2, config={})
    await stores.projects.transition(project.project_id, expected=Phase.INTAKE, to=Phase.BUILD)
    await stores.jobs.enqueue(
        EnqueueRequest(
            project_id=project.project_id,
            cycle=1,
            phase=Phase.BUILD,
            kind="build.verify",
            idempotency_key="v",
            work_item_id="ws",
            payload={"verification": {"commands": ["pytest x"]}},
        )
    )
    return project


async def test_settings_are_not_changed_under_work_they_would_break(
    stores: Persistence, tmp_path: Path
) -> None:
    project = await _mid_build(stores, tmp_path)
    store, pid = stores.settings_store, project.project_id

    preview = await store.preview(pid, declared=DECLARED, tables=("gates",), replan=False)
    with pytest.raises(ConfigRefreshRefused, match="'ws'"):
        await store.refresh(
            pid,
            declared=DECLARED,
            tables=("gates",),
            replan=False,
            reason="",
            by="a",
            account="a",
        )

    assert preview.blockers and preview.unfinished_jobs == 1 and not preview.written
    settled = await stores.projects.get(pid)
    assert settled is not None and settled.config == {}


async def test_settings_are_written_when_no_work_stands_in_the_way(
    stores: Persistence, tmp_path: Path
) -> None:
    project = await stores.projects.create("demo", tmp_path, max_cycles=2, config={"k": 1})

    report = await stores.settings_store.refresh(
        project.project_id,
        declared=DECLARED,
        tables=("gates",),
        replan=False,
        reason="",
        by="a",
        account="a",
    )

    assert report.written and report.project.config == {"k": 1, **DECLARED}
    settled = await stores.projects.get(project.project_id)
    assert settled is not None and settled.config == report.project.config


async def test_a_plan_is_made_again_in_the_next_cycle(stores: Persistence, tmp_path: Path) -> None:
    project = await _mid_build(stores, tmp_path)
    store, pid = stores.settings_store, project.project_id

    assert await store.plan_again(pid, cycle=1, keep_job_id=uuid4(), notes="n", by="a") == ()
    # The same answer replayed: the project has moved on, so nothing more happens.
    assert await store.plan_again(pid, cycle=1, keep_job_id=uuid4(), notes="n", by="a") == ()

    settled = await stores.projects.get(pid)
    assert settled is not None and settled.cycle == 2
    (old,) = await stores.jobs.list_for_cycle(pid, cycle=1, kind="build.verify")
    assert old.state is JobState.CANCELLED
    (new,) = await stores.jobs.list_for_cycle(pid, cycle=2, kind="build.decompose")
    assert new.state is JobState.READY


async def test_the_job_that_asked_for_the_new_plan_is_left_running(
    stores: Persistence, tmp_path: Path
) -> None:
    project = await _mid_build(stores, tmp_path)
    pid = project.project_id
    asking = await stores.jobs.claim(pid, owner="w", lease=timedelta(minutes=5))
    assert asking is not None

    blockers = await stores.settings_store.plan_again(
        pid, cycle=1, keep_job_id=asking.id, notes="", by="a"
    )

    assert blockers == ()
    (kept,) = await stores.jobs.list_for_cycle(pid, cycle=1, kind="build.verify")
    assert kept.state is JobState.LEASED


@pytest.mark.parametrize(
    ("max_cycles", "payload", "said"),
    [
        (1, {}, "is the last one"),
        (2, {"direct": {"checks": [], "items": [], "findings": []}}, "your own"),
    ],
)
async def test_a_plan_that_cannot_be_made_again_says_why_and_changes_nothing(
    stores: Persistence,
    tmp_path: Path,
    max_cycles: int,
    payload: dict[str, object],
    said: str,
) -> None:
    project = await stores.projects.create("demo", tmp_path, max_cycles=max_cycles, config={})
    pid = project.project_id
    await stores.projects.transition(pid, expected=Phase.INTAKE, to=Phase.BUILD)
    await stores.jobs.enqueue(
        EnqueueRequest(
            project_id=pid,
            cycle=1,
            phase=Phase.BUILD,
            kind="build.decompose",
            idempotency_key="d",
            payload=payload,
        )
    )

    blockers = await stores.settings_store.plan_again(
        pid, cycle=1, keep_job_id=uuid4(), notes="", by="a"
    )

    assert said in "; ".join(blockers)
    settled = await stores.projects.get(pid)
    assert settled is not None and settled.cycle == 1


async def test_an_unknown_project_has_no_settings_to_refresh(stores: Persistence) -> None:
    with pytest.raises(UnknownProject):
        await stores.settings_store.preview(
            uuid4(), declared=DECLARED, tables=("gates",), replan=False
        )


async def test_a_park_records_its_error_only_when_given_one(
    stores: Persistence, tmp_path: Path
) -> None:
    project = await _project(stores, tmp_path)
    for key in ("a", "b"):
        await _enqueue(stores, project, key)
    given = {"class": "engine", "detail": "kept at /a"}

    recorded = []
    for error in (given, None):
        job = await stores.jobs.claim(project.project_id, owner="w", lease=timedelta(minutes=1))
        assert job is not None
        assert await stores.jobs.park(job.id, owner="w", error=error)
        parked = await stores.jobs.get(job.id)
        assert parked is not None
        recorded.append(parked.last_error)

    assert recorded == [given, None]


async def _in_design(stores: Persistence, tmp_path: Path) -> ProjectRecord:
    project = await _project(stores, tmp_path)
    moved = await stores.projects.transition(
        project.project_id, expected=Phase.INTAKE, to=Phase.DESIGN
    )
    await stores.jobs.enqueue(
        EnqueueRequest(
            project_id=project.project_id,
            cycle=1,
            phase=Phase.DESIGN,
            kind="design.interview",
            idempotency_key="interview",
        )
    )
    return moved


async def test_skipping_design_stops_its_work_and_queues_build(
    stores: Persistence, tmp_path: Path
) -> None:
    project = await _in_design(stores, tmp_path)
    before = await stores.design_skips.preview(project.project_id)

    settled = await stores.design_skips.skip(
        project.project_id, direct=DirectBuild(checks=("make",)), criteria=1, by="op"
    )

    assert (before.unfinished_jobs, before.running_jobs) == (1, 0)
    assert settled.phase is Phase.BUILD
    (entry,) = await stores.jobs.list_for_cycle(project.project_id, cycle=1, kind="build.decompose")
    (interview,) = await stores.jobs.list_for_cycle(
        project.project_id, cycle=1, kind="design.interview"
    )
    assert interview.state is JobState.CANCELLED and entry.state is JobState.READY


async def test_a_running_design_job_or_another_phase_refuses_a_skip(
    stores: Persistence, tmp_path: Path
) -> None:
    project = await _in_design(stores, tmp_path)
    await stores.jobs.claim(project.project_id, owner="w", lease=timedelta(minutes=1))

    with pytest.raises(DesignSkipRefused):
        await stores.design_skips.skip(
            project.project_id, direct=DirectBuild(), criteria=1, by="op"
        )
    (tmp_path / "other").mkdir()
    fresh = await stores.projects.create("other", tmp_path / "other", max_cycles=3, config={})
    with pytest.raises(DesignSkipRefused):
        await stores.design_skips.skip(fresh.project_id, direct=DirectBuild(), criteria=1, by="op")


async def test_a_skip_the_phase_guard_refuses_leaves_the_interview_queued(
    stores: Persistence, tmp_path: Path
) -> None:
    project = await _in_design(stores, tmp_path)

    with pytest.raises(DesignSkipRefused):
        await stores.design_skips.skip(
            project.project_id, direct=DirectBuild(), criteria=0, by="op"
        )

    (interview,) = await stores.jobs.list_for_cycle(
        project.project_id, cycle=1, kind="design.interview"
    )
    unchanged = await stores.projects.get(project.project_id)
    assert interview.state is JobState.READY
    assert unchanged is not None and unchanged.phase is Phase.DESIGN


async def _finished(
    stores: Persistence, tmp_path: Path, config: dict[str, object] | None = None
) -> ProjectRecord:
    project = await stores.projects.create("greeter", tmp_path, max_cycles=3, config=config or {})
    for expected, to in (
        (Phase.INTAKE, Phase.DESIGN),
        (Phase.DESIGN, Phase.BUILD),
        (Phase.BUILD, Phase.REVIEW),
        (Phase.REVIEW, Phase.DONE),
    ):
        project = await stores.projects.transition(project.project_id, expected=expected, to=to)
    return project


@pytest.mark.parametrize("finished", [True, False], ids=["finished", "new"])
async def test_starting_deployment_opts_in_and_queues_its_interview(
    stores: Persistence, tmp_path: Path, finished: bool
) -> None:
    config: dict[str, object] = {"deploy": {"target": "azure", "skip": True}}
    project = (
        await _finished(stores, tmp_path, config)
        if finished
        else await stores.projects.create("greeter", tmp_path, max_cycles=3, config=config)
    )

    settled = await stores.deployment_starts.start(project.project_id, by="op")

    assert settled.phase is Phase.DEPLOY
    stored = await stores.projects.get(project.project_id)
    assert stored is not None and stored.config["deploy"] == {"target": "azure"}
    (job,) = await stores.jobs.list_for_cycle(project.project_id, cycle=1, kind="deploy.design")
    assert (job.phase, job.state) == (Phase.DEPLOY, JobState.READY)
    (event,) = [
        e
        for e in await stores.ledger.all_for_project(project.project_id)
        if e.kind is EventKind.DEPLOYMENT_OPTED_IN
    ]
    assert dict(event.payload) == {"choice": "deploy", "source": "deploy.start", "by": "op"}


async def test_a_table_that_only_skipped_is_removed_when_deployment_starts(
    stores: Persistence, tmp_path: Path
) -> None:
    project = await _finished(stores, tmp_path, {"deploy": {"skip": True}})

    settled = await stores.deployment_starts.start(project.project_id, by="op")

    assert "deploy" not in settled.config


async def test_deployment_starts_only_for_a_new_or_finished_project(
    stores: Persistence, tmp_path: Path
) -> None:
    project = await _in_design(stores, tmp_path)

    with pytest.raises(DeploymentStartRefused, match="design"):
        await stores.deployment_starts.start(project.project_id, by="op")
    with pytest.raises(DeploymentStartRefused):
        await stores.deployment_starts.start(uuid4(), by="op")

    assert EventKind.DEPLOYMENT_OPTED_IN not in await _kinds(stores, project)


async def test_a_finished_project_is_not_reopened_over_a_live_one(
    stores: Persistence, tmp_path: Path
) -> None:
    project = await _finished(stores, tmp_path)
    await stores.projects.create("next", tmp_path, max_cycles=3, config={})

    with pytest.raises(CheckoutHeld):
        await stores.deployment_starts.start(project.project_id, by="op")

    stored = await stores.projects.get(project.project_id)
    assert stored is not None and stored.phase is Phase.DONE
    assert EventKind.DEPLOYMENT_OPTED_IN not in await _kinds(stores, project)
    assert await stores.jobs.list_for_cycle(project.project_id, cycle=1, kind="deploy.design") == ()


async def test_a_project_past_its_cycle_cap_is_not_deployed(
    stores: Persistence, tmp_path: Path
) -> None:
    project = await stores.projects.create("greeter", tmp_path, max_cycles=1, config={})
    for expected, to, cycle in (
        (Phase.INTAKE, Phase.DESIGN, 1),
        (Phase.DESIGN, Phase.BUILD, 1),
        (Phase.BUILD, Phase.REVIEW, 1),
        (Phase.REVIEW, Phase.DONE, 2),
    ):
        await stores.projects.transition(project.project_id, expected=expected, to=to, cycle=cycle)

    with pytest.raises(DeploymentStartRefused, match="max_cycles"):
        await stores.deployment_starts.start(project.project_id, by="op")
