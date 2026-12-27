# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The other repositories over PostgreSQL's recorded answers (#437, #438).

Each scenario runs against PostgreSQL and, in the default tier, from the transcript
recorded there. Ids and clocks come back from the database; the ones a test chooses are
constants, so a replay is exact.

Module-level test functions rather than a class with an interface beside it (ADR-0016)."""

from datetime import UTC, datetime, timedelta
from uuid import UUID

import pytest

from vibey.application.engine.contracts.engine_event import EngineEvent
from vibey.application.engine.contracts.enqueue_request import EnqueueRequest
from vibey.application.engine.contracts.forge_record_row import ForgeRecordRow
from vibey.application.engine.contracts.human_gate_request import HumanGateRequest
from vibey.domain.engine.models.acp_session_limit_reached import AcpSessionLimitReached
from vibey.domain.engine.models.cap_field import CapField
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.gate_already_answered import GateAlreadyAnswered
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.session_event_conflict import SessionEventConflict
from vibey.domain.engine.models.unknown_project import UnknownProject
from vibey.domain.engine.services.budget_caps import BudgetCaps
from vibey.domain.engine.services.defect import Defect
from vibey.domain.engine.services.gate_notice import GateNotice
from vibey.infrastructure.engine.repositories.interfaces.postgres_orm_interface import (
    PostgresOrmInterface,
)
from vibey.infrastructure.engine.repositories.postgres_acp_session_repository import (
    PostgresAcpSessionRepository,
)
from vibey.infrastructure.engine.repositories.postgres_engine_dispatch_store import (
    PostgresEngineDispatchStore,
)
from vibey.infrastructure.engine.repositories.postgres_forge_record_repository import (
    PostgresForgeRecordRepository,
)
from vibey.infrastructure.engine.repositories.postgres_gate_notice_store import (
    PostgresGateNoticeStore,
)
from vibey.infrastructure.engine.repositories.postgres_human_gate_repository import (
    PostgresHumanGateRepository,
)
from vibey.infrastructure.engine.repositories.postgres_job_failure_history import (
    PostgresJobFailureHistory,
)
from vibey.infrastructure.engine.repositories.postgres_job_repository import PostgresJobRepository
from vibey.infrastructure.engine.repositories.postgres_ledger_repository import (
    PostgresLedgerRepository,
)
from vibey.infrastructure.engine.repositories.postgres_pairing_ledger import PostgresPairingLedger
from vibey.infrastructure.engine.repositories.postgres_project_abandonment_store import (
    PostgresProjectAbandonmentStore,
)
from vibey.infrastructure.engine.repositories.postgres_project_budget_store import (
    PostgresProjectBudgetStore,
)
from vibey.infrastructure.engine.repositories.postgres_project_repository import (
    PostgresProjectRepository,
)
from vibey.infrastructure.engine.repositories.postgres_run_input_ledger import (
    PostgresRunInputLedger,
)
from vibey.infrastructure.engine.repositories.postgres_ultra_control_store import (
    PostgresUltraControlStore,
)

LEASE = timedelta(minutes=10)
AT = datetime(2026, 9, 24, 12, 0, tzinfo=UTC)
NOBODY = UUID("00000000-0000-4000-8000-000000000001")
SESSION = "00000000-0000-4000-8000-000000000002"


async def _claimed(repo: PostgresJobRepository, project_id: UUID, subject: str):
    await repo.enqueue(
        EnqueueRequest(
            project_id=project_id,
            cycle=1,
            phase=Phase.BUILD,
            kind="build.implement",
            idempotency_key=f"key-{subject}",
        )
    )
    job = await repo.claim(project_id, owner="w1", lease=LEASE)
    assert job is not None
    return job


async def test_a_gate_is_raised_answered_once_and_read_back(
    sql_orm: PostgresOrmInterface, sql_project_id: UUID
) -> None:
    jobs = PostgresJobRepository(sql_orm)
    gates = PostgresHumanGateRepository(sql_orm)
    job = await _claimed(jobs, sql_project_id, "gated")
    assert await jobs.park(job.id, owner="w1")
    request = HumanGateRequest(kind="approval", prompt="proceed?")
    gate = await gates.raise_gate(sql_project_id, job.id, request)
    loose = await gates.raise_gate(sql_project_id, None, request)
    assert [g.gate_id for g in await gates.open_for_project(sql_project_id)] == [
        gate.gate_id,
        loose.gate_id,
    ]
    assert len(await gates.open_all()) == 2
    latest = await gates.latest_for_job(job.id)
    assert latest is not None and latest.gate_id == gate.gate_id
    assert await gates.latest_for_job(NOBODY, include_queue_gates=True) is None

    answer = {"verdict": "accept"}
    first = await gates.answer_once(
        gate.gate_id, answer=answer, answered_by="adam", account=None, request_id="r1"
    )
    again = await gates.answer_once(
        gate.gate_id, answer=answer, answered_by="adam", account=None, request_id="r1"
    )
    assert not first.replayed and again.replayed
    with pytest.raises(GateAlreadyAnswered):
        await gates.answer(gate.gate_id, answer=answer, answered_by="eve", request_id="r2")
    read = await gates.get(gate.gate_id)
    assert read is not None and read.answered_by == "adam"
    assert await gates.get(NOBODY) is None


async def test_failures_and_dispatch_records_are_read_back(
    sql_orm: PostgresOrmInterface, sql_project_id: UUID
) -> None:
    jobs = PostgresJobRepository(sql_orm)
    history = PostgresJobFailureHistory(sql_orm)
    store = PostgresEngineDispatchStore(sql_orm)
    pid = sql_project_id
    job = await _claimed(jobs, pid, "work")
    assert await jobs.assign_engine(job.id, owner="w1", engine_id=EngineId.CLAUDELOOP)

    normalizer = Defect.failure_normalizer()
    for detail in ("ImportError one", "AssertionError two"):
        await history.record(job, normalizer.signature("work", detail), detail=detail)
    recent = await history.recent(job, limit=5)
    assert [s.excerpt for s in recent] == ["AssertionError two", "ImportError one"]

    assert await store.in_flight(excluding=NOBODY) == {EngineId.CLAUDELOOP: 1}
    assert await store.slot_wait_started(pid, job.id, job.attempts) is None
    assert await store.record_slot_wait(job, payload={"attempt": job.attempts}, at=AT) == AT
    later = AT + timedelta(minutes=1)
    assert await store.record_slot_wait(job, payload={"attempt": job.attempts}, at=later) == AT
    reserve = {"engine_id": EngineId.CLAUDELOOP, "payload": {}, "cap": 1, "since": AT, "at": AT}
    assert await store.reserve_overflow(job, **reserve)
    assert not await store.reserve_overflow(job, **reserve)
    assert await store.paid_overflow_count(pid, since=AT) == 1
    assert await store.latest_measurement(pid) is None
    await store.record_measurement(pid, payload={"local": 1}, at=AT)
    assert await store.latest_measurement(pid) == {"local": 1}
    sessions = await store.local_sessions(
        pid, [EngineId.CLAUDELOOP], since=AT - timedelta(days=1), until=later
    )
    assert [s.engine_id for s in sessions] == [EngineId.CLAUDELOOP]
    with pytest.raises(UnknownProject):
        await store.record_measurement(NOBODY, payload={}, at=AT)


async def test_a_project_is_capped_controlled_and_abandoned(
    sql_orm: PostgresOrmInterface, sql_project_id: UUID
) -> None:
    pid = sql_project_id
    jobs = PostgresJobRepository(sql_orm)
    gates = PostgresHumanGateRepository(sql_orm)
    projects = PostgresProjectRepository(sql_orm)
    budget = PostgresProjectBudgetStore(sql_orm)
    planner = BudgetCaps.cap_change_planner()

    set_both = planner.setting(max_dollars=5, max_turns=10)
    changed = await budget.apply(pid, set_both, by="adam", account="local", at=AT)
    assert len(changed.changes) == 2
    assert not (await budget.apply(pid, set_both, by="adam", account="local", at=AT)).changes
    cleared = planner.clearing([CapField.MAX_CYCLE_TURNS])
    assert (await budget.apply(pid, cleared, by="adam", account="local", at=AT)).changes
    with pytest.raises(UnknownProject):
        await budget.apply(NOBODY, set_both, by="adam", account="local", at=AT)

    ultra = PostgresUltraControlStore(sql_orm)
    await ultra.record(pid, EventKind.ULTRA_STARTED, {"by": "adam"}, at=AT)
    with pytest.raises(UnknownProject):
        await ultra.record(NOBODY, EventKind.ULTRA_STARTED, {}, at=AT)
    assert await PostgresPairingLedger(sql_orm).record(EventKind.HUB_DEVICE_PAIRED, {}, AT) == 1

    listed = await projects.list_all()
    assert [p.project_id for p in listed] == [pid]
    latest = await projects.get_latest()
    assert latest is not None and latest.project_id == pid
    assert (await projects.get(pid)) is not None
    assert await projects.get(NOBODY) is None
    designing = await projects.transition(pid, expected=Phase.INTAKE, to=Phase.DESIGN)
    assert designing.phase is Phase.DESIGN
    replay = await projects.transition(pid, expected=Phase.INTAKE, to=Phase.DESIGN)
    assert replay.phase is Phase.DESIGN
    with pytest.raises(ValueError, match="not in expected phase"):
        await projects.transition(pid, expected=Phase.BUILD, to=Phase.REVIEW)

    job = await _claimed(jobs, pid, "open")
    assert await jobs.park(job.id, owner="w1")
    await gates.raise_gate(pid, job.id, HumanGateRequest(kind="approval", prompt="go?"))
    store = PostgresProjectAbandonmentStore(sql_orm, projects=projects)
    preview = await store.preview(pid)
    assert [j.id for j in preview.jobs] == [job.id] and len(preview.gates) == 1
    done = await store.abandon(pid, reason="stop", by="adam", account="local")
    assert done.written and len(done.gates) == 1
    assert (await store.preview(pid)).already_abandoned
    assert (await store.abandon(pid, reason="stop", by="adam", account="local")).written is False
    with pytest.raises(UnknownProject):
        await store.preview(NOBODY)


async def test_notices_inputs_and_forge_records_are_kept_once(
    sql_orm: PostgresOrmInterface, sql_project_id: UUID
) -> None:
    pid = sql_project_id
    notices = PostgresGateNoticeStore(sql_orm)
    notice = GateNotice(project_id=pid, gate_id=NOBODY, gate_kind="approval", job_id=None, notice=0)
    assert await notices.record(notice)
    assert not await notices.record(notice)
    assert await notices.recorded(pid) == {NOBODY: frozenset({0})}

    ledger = PostgresLedgerRepository(sql_orm)
    inputs = PostgresRunInputLedger(ledger)
    added = EngineEvent(
        kind=EventKind.ARTIFACT_PRODUCED.value,
        at=AT,
        payload={"artifact_type": "vibey_run_input", "name": "spec"},
    )
    await inputs.record(project_id=pid, cycle=1, event=added)
    with pytest.raises(ValueError, match="nothing was recorded"):
        await inputs.record(
            project_id=pid, cycle=1, event=EngineEvent(kind="nothing", at=AT, payload={})
        )
    await inputs.added(pid)

    forge = PostgresForgeRecordRepository(sql_orm)
    row = ForgeRecordRow(
        forge="forgejo",
        repository="vibey",
        forge_class="issue",
        position=1,
        native_class="issue",
        native_id="1",
        captured_at=AT,
        payload_sha256="0" * 64,
        prev=None,
        sha256="1" * 64,
        record="{}",
    )
    assert await forge.append([]) == 0
    assert await forge.append([row]) == 1
    assert await forge.append([row]) == 0
    assert list(await forge.chain("forgejo", "vibey", "issue")) == ["{}"]
    assert await forge.latest_manifest("forgejo", "vibey") is None
    assert await forge.append_manifest("forgejo", "vibey", AT.isoformat(), "m1") == 1
    assert await forge.append_manifest("forgejo", "vibey", AT.isoformat(), "m2") == 2
    assert await forge.latest_manifest("forgejo", "vibey") == "m2"


async def test_an_acp_session_keeps_one_event_per_seq_up_to_its_cap(
    sql_orm: PostgresOrmInterface,
) -> None:
    repo = PostgresAcpSessionRepository(sql_orm)
    assert await repo.owner(SESSION) is None
    assert await repo.create(SESSION, "/work", "agent", limit=1)
    assert not await repo.create(SESSION, "/work", "agent", limit=5)
    assert await repo.owner(SESSION) == ("agent", "/work")
    assert await repo.append(SESSION, 1, "title", {"title": "t"}, limit=2)
    assert await repo.append(SESSION, 1, "title", {"title": "t"}, limit=2)
    with pytest.raises(SessionEventConflict):
        await repo.append(SESSION, 1, "title", {"title": "u"}, limit=2)
    with pytest.raises(AcpSessionLimitReached):
        await repo.append(SESSION, 3, "mode", {}, limit=2)
    assert [e.seq for e in await repo.events_after(SESSION, 0, 10)] == [1]
    (listed,) = await repo.list("agent", cwd="/work", cursor=None, limit=5)
    assert listed.title == "t" and not listed.closed
    after = await repo.list("agent", cwd=None, cursor=(listed.updated_at, SESSION), limit=5)
    assert after == ()
    summary = await repo.summary(SESSION)
    assert summary.newest_seq == 1 and summary.title == {"title": "t"}
