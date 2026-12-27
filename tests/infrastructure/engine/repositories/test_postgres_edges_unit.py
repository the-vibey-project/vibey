# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The repositories' edges with no server (#437): injected collaborators, rows a newer
vibey wrote, lost races, and what telemetry is told.

Each result is scripted in the order the repository asks for it."""

from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from uuid import UUID

import pytest
from sqlalchemy.exc import DBAPIError

from tests.fakes.orm import FakeOrm, FakeResult
from vibey.application.engine.contracts.engine_event import EngineEvent
from vibey.application.engine.contracts.engine_health_record import EngineHealthRecord
from vibey.application.engine.contracts.rotation_cursor import RotationCursor
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.lease_reap_incomplete import LeaseReapIncomplete
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.reorder_conflict import ReorderConflict
from vibey.domain.engine.models.wrong_phase import WrongPhase
from vibey.domain.engine.services.dead_letter import DeadLetter
from vibey.domain.engine.services.defect import Defect
from vibey.domain.engine.services.job import Job
from vibey.domain.engine.services.ledger_query import LedgerQuery
from vibey.infrastructure.engine.repositories.postgres_acp_session_repository import (
    PostgresAcpSessionRepository,
)
from vibey.infrastructure.engine.repositories.postgres_build_ledger import PostgresBuildLedger
from vibey.infrastructure.engine.repositories.postgres_engine_dispatch_store import (
    PostgresEngineDispatchStore,
)
from vibey.infrastructure.engine.repositories.postgres_engine_health_repository import (
    PostgresEngineHealthRepository,
)
from vibey.infrastructure.engine.repositories.postgres_gate_notice_store import (
    PostgresGateNoticeStore,
)
from vibey.infrastructure.engine.repositories.postgres_handoff_repository import (
    PostgresHandoffRepository,
)
from vibey.infrastructure.engine.repositories.postgres_human_gate_repository import (
    PostgresHumanGateRepository,
)
from vibey.infrastructure.engine.repositories.postgres_job_failure_history import (
    PostgresJobFailureHistory,
)
from vibey.infrastructure.engine.repositories.postgres_job_priority_store import (
    PostgresJobPriorityStore,
)
from vibey.infrastructure.engine.repositories.postgres_job_repository import PostgresJobRepository
from vibey.infrastructure.engine.repositories.postgres_ledger_repository import (
    PostgresLedgerRepository,
)
from vibey.infrastructure.engine.repositories.postgres_ledger_search_repository import (
    PostgresLedgerSearchRepository,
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
from vibey.infrastructure.engine.repositories.postgres_queue_reap_store import (
    PostgresQueueReapStore,
)
from vibey.infrastructure.engine.repositories.postgres_review_ledger import PostgresReviewLedger
from vibey.infrastructure.engine.repositories.postgres_rotation_cursor_repository import (
    PostgresRotationCursorRepository,
)
from vibey.infrastructure.engine.repositories.postgres_ultra_control_store import (
    PostgresUltraControlStore,
)

PID = UUID("00000000-0000-4000-8000-000000000001")
JOB = UUID("00000000-0000-4000-8000-000000000002")
AT = datetime(2026, 9, 24, 12, 0, tzinfo=UTC)
NEWER = SimpleNamespace(value="a-newer-phase")
ANY: Any = object()


def _project(phase: str = "build", **overrides: object) -> dict[str, object]:
    row: dict[str, object] = {
        "id": PID,
        "name": "demo",
        "repo_path": "/tmp/demo",
        "phase": phase,
        "cycle": 1,
        "max_cycles": 3,
        "config": {},
        "created_at": AT,
        "updated_at": AT,
    }
    row.update(overrides)
    return row


def _one(row: dict[str, object]) -> FakeResult:
    return FakeResult([row])


def _database_error(sqlstate: str) -> DBAPIError:
    original = Exception("no")
    original.sqlstate = sqlstate  # type: ignore[attr-defined]
    return DBAPIError("SELECT", {}, original)


def _job(**overrides: object) -> dict[str, object]:
    """A whole `job` row, as a write returns it."""
    row: dict[str, object] = dict.fromkeys(
        (
            "work_item_id",
            "lease_owner",
            "lease_expires_at",
            "assigned_engine",
            "bump_seq",
            "last_error",
        )
    )
    row.update(
        id=JOB,
        project_id=PID,
        cycle=1,
        phase="build",
        kind="build.implement",
        idempotency_key="k",
        state="ready",
        priority=0,
        run_after=AT,
        attempts=1,
        max_attempts=3,
        payload={},
        requirement={},
        created_at=AT,
        updated_at=AT,
        dispatch_seq=1,
        bump_named=False,
    )
    row.update(overrides)
    return row


class _Telemetry:
    def __init__(self) -> None:
        self.told: list[tuple[object, ...]] = []

    def __getattr__(self, name: str) -> Any:
        return lambda *args: self.told.append((name, *args))


class _Appender:
    def __init__(self) -> None:
        self.drafts: list[object] = []

    async def append(self, conn: object, draft: object) -> object:
        self.drafts.append(draft)
        return draft


def test_collaborators_given_are_the_ones_used() -> None:
    orm = FakeOrm()

    built = [
        PostgresGateNoticeStore(orm, drafts=ANY),  # type: ignore[arg-type]
        PostgresHumanGateRepository(orm, drafts=ANY),  # type: ignore[arg-type]
        PostgresJobFailureHistory(orm, drafts=ANY),  # type: ignore[arg-type]
        PostgresJobPriorityStore(orm, drafts=ANY),  # type: ignore[arg-type]
        PostgresProjectAbandonmentStore(orm, projects=ANY, drafts=ANY),  # type: ignore[arg-type]
        PostgresProjectBudgetStore(orm, drafts=ANY),  # type: ignore[arg-type]
        PostgresProjectRepository(orm, drafts=ANY, rows=ANY),  # type: ignore[arg-type]
        PostgresQueueReapStore(orm, drafts=ANY),  # type: ignore[arg-type]
        PostgresRotationCursorRepository(orm, rows=ANY),  # type: ignore[arg-type]
        PostgresLedgerRepository(orm, appender=ANY),  # type: ignore[arg-type]
        PostgresEngineHealthRepository(orm, rows=ANY),  # type: ignore[arg-type]
    ]

    assert len(built) == 11 and orm.connection.statements == []


def test_a_handoff_envelope_says_how_its_values_are_written() -> None:
    write = PostgresHandoffRepository._json_default

    assert write(PID) == str(PID)
    assert write(AT) == AT.isoformat()
    assert write(Phase.BUILD) == "build"
    with pytest.raises(TypeError, match="not JSON serializable"):
        write(object())


async def test_an_unknown_engine_event_is_not_appended_to_the_build_ledger() -> None:
    ledger = _Appender()

    await PostgresBuildLedger(ledger).record(  # type: ignore[arg-type]
        project_id=PID,
        cycle=1,
        job_id=JOB,
        engine_id=None,
        correlation_id=PID,
        event=EngineEvent(kind="nobody-knows", at=AT, payload={}),
    )

    assert ledger.drafts == []


async def test_the_review_ledger_reads_the_projects_events() -> None:
    orm = FakeOrm()
    ledger = PostgresReviewLedger(PostgresLedgerRepository(orm))  # type: ignore[arg-type]

    assert await ledger.all_for_project(PID) == ()


async def test_a_search_across_projects_and_a_counted_append() -> None:
    telemetry = _Telemetry()
    search = PostgresLedgerSearchRepository(FakeOrm())  # type: ignore[arg-type]
    ledger = PostgresLedgerRepository(FakeOrm(), appender=_Appender(), telemetry=telemetry)  # type: ignore[arg-type]
    draft = SimpleNamespace(
        project_id=PID,
        kind=EventKind.PHASE_TRANSITIONED,
        payload={},
        job_id=None,
        causation_id=None,
    )

    assert (await search.search_all(LedgerQuery())).events == ()
    await ledger.append(draft)  # type: ignore[arg-type]

    assert telemetry.told[0][:3] == ("record_ledger_append", PID, "PhaseTransitioned")


async def test_the_job_queue_tells_telemetry_what_happened() -> None:
    orm = FakeOrm(_one(_job(state="succeeded")), FakeResult([{"state": "ready", "count": 2}]))
    telemetry = _Telemetry()
    events = _Appender()

    class _Reaper:
        async def reap_leases(self) -> tuple[object, ...]:
            return ()

    repo = PostgresJobRepository(
        orm,  # type: ignore[arg-type]
        telemetry=telemetry,  # type: ignore[arg-type]
        reaper=_Reaper(),  # type: ignore[arg-type]
        events=events,  # type: ignore[arg-type]
    )

    assert await repo.ack(JOB, owner="w1")
    assert await repo.reap() == 0
    await repo.queue_depth(PID)

    assert [told[0] for told in telemetry.told] == [
        "record_job_transition",
        "record_leases_reaped",
        "record_queue_depth",
    ]
    assert [draft.kind for draft in events.drafts] == [EventKind.JOB_SUCCEEDED]  # type: ignore[attr-defined]


async def test_an_engine_a_newer_vibey_assigned_is_not_counted() -> None:
    orm = FakeOrm(FakeResult([{"assigned_engine": "newer", "taken": 3}]))

    assert await PostgresEngineDispatchStore(orm).in_flight(excluding=JOB) == {}  # type: ignore[arg-type]


async def test_dispatch_records_nothing_under_a_phase_this_vibey_does_not_know() -> None:
    orm = FakeOrm(_one(_project("a-newer-phase")))
    store = PostgresEngineDispatchStore(orm)  # type: ignore[arg-type]

    with pytest.raises(WrongPhase, match="dispatch measurement"):
        await store.record_measurement(PID, payload={}, at=AT)
    with pytest.raises(WrongPhase, match="dispatch records nothing"):
        await store.record_slot_wait(
            SimpleNamespace(id=JOB, phase=NEWER),
            payload={},
            at=AT,  # type: ignore[arg-type]
        )


def _health(**overrides: object) -> EngineHealthRecord:
    values: dict[str, Any] = dict.fromkeys(EngineHealthRecord.__dataclass_fields__)
    values.update(project_id=PID, engine_id="claudeloop", circuit="closed")
    values.update(overrides)
    return EngineHealthRecord(**values)


async def test_engine_health_writes_only_what_it_knows() -> None:
    repo = PostgresEngineHealthRepository(FakeOrm())  # type: ignore[arg-type]

    with pytest.raises(ValueError, match="unknown circuit"):
        await repo.upsert(_health(circuit="ajar"))
    with pytest.raises(ValueError, match="'newer'"):
        await repo.upsert(_health(engine_id="newer"))
    with pytest.raises(LookupError, match="no row returned"):
        await repo.upsert(_health())


async def test_a_notice_payload_no_vibey_wrote_is_passed_over() -> None:
    orm = FakeOrm(
        FakeResult(),  # no sealed segment is short of raw rows
        FakeResult([{"gate_id": None, "notice": "0"}, {"gate_id": str(PID), "notice": "x"}]),
    )

    assert await PostgresGateNoticeStore(orm).recorded(PID) == {}  # type: ignore[arg-type]


async def test_a_failure_is_not_recorded_under_an_unknown_phase_and_bad_payloads_skip() -> None:
    # No sealed segment is short of raw rows, then one row with a payload no vibey wrote.
    orm = FakeOrm(FakeResult(), FakeResult([{}]))  # type: ignore[list-item]
    history = PostgresJobFailureHistory(orm)  # type: ignore[arg-type]
    job = SimpleNamespace(id=JOB, project_id=PID, phase=NEWER)

    with pytest.raises(ValueError, match="unknown here"):
        await history.record(job, ANY, detail="x")  # type: ignore[arg-type]
    assert await history.recent(job, limit=1) == ()  # type: ignore[arg-type]


async def test_a_deadlock_is_a_reorder_conflict_and_another_error_is_itself() -> None:
    context = SimpleNamespace(project_id=PID)

    for sqlstate, raised in (("40P01", ReorderConflict), ("42501", DBAPIError)):
        store = PostgresJobPriorityStore(FakeOrm(_database_error(sqlstate)))  # type: ignore[arg-type]
        with pytest.raises(raised):
            await store.bump(JOB, context=context, at=AT)  # type: ignore[arg-type]


def test_a_job_left_in_the_lane_is_said() -> None:
    say = PostgresJobPriorityStore._skipping

    assert say("done", ()) == "done"
    assert say("", (JOB,)).startswith("left in the lane: 1 job this")
    assert say("done", (JOB, PID)).startswith("done; left in the lane: 2 jobs ")


async def test_a_pairing_is_refused_over_a_project_in_an_unknown_phase() -> None:
    ledger = PostgresPairingLedger(FakeOrm(_one(_project("a-newer-phase"))))  # type: ignore[arg-type]

    with pytest.raises(WrongPhase, match="pairing"):
        await ledger.record(EventKind.HUB_DEVICE_PAIRED, {}, AT)


async def test_ultra_is_recorded_only_as_itself_and_in_a_known_phase() -> None:
    store = PostgresUltraControlStore(FakeOrm(_one(_project("a-newer-phase"))))  # type: ignore[arg-type]

    with pytest.raises(ValueError, match="is not"):
        await store.record(PID, EventKind.PHASE_TRANSITIONED, {}, at=AT)
    with pytest.raises(WrongPhase, match="does not know"):
        await store.record(PID, EventKind.ULTRA_STARTED, {}, at=AT)


def test_only_a_refused_notification_counts_as_failed() -> None:
    failed = PostgresProjectRepository._notification_failed

    assert not failed({"enabled": False, "error": "x"})
    assert failed({"enabled": True, "error": "x"})
    assert failed({"enabled": True, "webhooks": [True, False]})
    assert not failed({"enabled": True, "webhooks": [True]})


async def test_an_insert_that_returns_nothing_and_an_error_not_the_databases() -> None:
    boom = RuntimeError("boom")
    repo = PostgresProjectRepository(FakeOrm(FakeResult(), boom))  # type: ignore[arg-type]

    with pytest.raises(LookupError, match="returned no row"):
        await repo.create("demo", Path("/tmp"), max_cycles=1, config={})
    with pytest.raises(RuntimeError, match="boom"):
        await repo.create("demo", Path("/tmp"), max_cycles=1, config={})


async def test_a_cursor_of_an_unknown_engine_is_never_written() -> None:
    repo = PostgresRotationCursorRepository(FakeOrm())  # type: ignore[arg-type]
    cursor = RotationCursor(
        project_id=PID,
        engine_id=SimpleNamespace(value="newer"),
        current=0,
        order=0,  # type: ignore[arg-type]
    )

    with pytest.raises(ValueError, match="'newer'"):
        await repo.upsert(cursor)


def _expired(job_id: UUID, *, attempts: int = 1, dispatch_seq: int = 1) -> dict[str, object]:
    return {
        "id": job_id,
        "project_id": PID,
        "cycle": 1,
        "phase": "build",
        "kind": "build.implement",
        "lease_owner": "w1",
        "lease_expires_at": AT,
        "attempts": attempts,
        "max_attempts": 3,
        "dispatch_seq": dispatch_seq,
        "run_after": AT,
    }


class _Writer:
    def __init__(self) -> None:
        self.written: list[object] = []

    async def write(self, conn: object, dispatch: object) -> None:
        self.written.append(dispatch)


async def test_one_lease_that_fails_does_not_stop_the_others() -> None:
    later = AT.replace(hour=13)
    writer = _Writer()
    orm = FakeOrm(
        FakeResult([{"id": PID}, {"id": JOB}, {"id": JOB}]),
        RuntimeError("lock lost"),
        FakeResult(),  # taken by another reaper
        _one(_expired(JOB)),
        FakeResult(scalar=later),
        _one(_job()),
        FakeResult(),
    )
    events = _Appender()
    store = PostgresQueueReapStore(orm, writer=writer, appender=events)  # type: ignore[arg-type]

    with pytest.raises(LeaseReapIncomplete, match="lock lost"):
        await store.reap_leases()

    assert len(writer.written) == 1
    assert [draft.kind for draft in events.drafts] == [  # type: ignore[attr-defined]
        EventKind.QUEUE_REAPED,
        EventKind.JOB_LEASE_EXPIRED,
    ]


async def test_a_lease_still_running_is_left() -> None:
    orm = FakeOrm(
        FakeResult([{"id": JOB}]),
        _one(_expired(JOB)),
        FakeResult(scalar=AT.replace(hour=11)),
    )

    assert await PostgresQueueReapStore(orm).reap_leases() == ()  # type: ignore[arg-type]


async def test_a_sighting_no_vibey_wrote_is_nothing_to_close() -> None:
    orm = FakeOrm(FakeResult(), FakeResult([{"project_id": PID, "payload": {}}]))

    assert await PostgresQueueReapStore(orm).open_sightings() == ()  # type: ignore[arg-type]


def test_a_replayable_dead_letter_is_not_kept_as_text_too() -> None:
    item = DeadLetter(queue="q.dlq", origin_queue="q", reason="rejected", body='{"a": 1}')

    payload = PostgresQueueReapStore._dead_letter_payload(item, origin_owned=True)

    assert payload["payload"] == {"a": 1} and "body" not in payload


async def test_an_event_another_writer_put_there_meanwhile_is_the_same_event() -> None:
    orm = FakeOrm(FakeResult([{"inserted": False, "same": False}]), FakeResult([{"same": True}]))

    assert await PostgresAcpSessionRepository(orm).append(  # type: ignore[arg-type]
        "s", 1, "title", {}, limit=2
    )


def _gate(kind: str, answer: dict[str, object]) -> FakeResult:
    row: dict[str, object] = dict.fromkeys(
        ("default_answer", "timeout_at", "answered_by", "answer_request_id")
    )
    row.update(
        gate_id=PID,
        project_id=PID,
        job_id=JOB,
        kind=kind,
        prompt="?",
        options=[],
        answer=answer,
        raised_at=AT,
        answered_at=AT,
    )
    return _one(row)


def _filed_under() -> FakeResult:
    """The project the answer's ledger event is filed under."""
    return _one(_project())


async def test_an_answer_dispatches_the_job_it_re_readies() -> None:
    writer = _Writer()
    telemetry = _Telemetry()
    orm = FakeOrm(
        _gate("approval", {"ok": True}),
        _filed_under(),
        _one(_job(dispatch_seq=2, kind="k")),
    )
    events = _Appender()
    gates = PostgresHumanGateRepository(
        orm,  # type: ignore[arg-type]
        appender=events,  # type: ignore[arg-type]
        dispatch_writer=writer,  # type: ignore[arg-type]
        telemetry=telemetry,  # type: ignore[arg-type]
    )

    await gates.answer(PID, answer={"ok": True}, answered_by="adam")

    assert len(writer.written) == 1
    assert telemetry.told == [("record_gate", PID, "approval", "answered")]
    assert [draft.kind for draft in events.drafts] == [  # type: ignore[attr-defined]
        EventKind.GATE_ANSWERED,
        EventKind.JOB_RELEASED,
    ]


async def test_a_job_that_moved_on_is_not_dispatched_and_an_abandoned_one_is_cancelled() -> None:
    writer = _Writer()
    moved_on = FakeOrm(_gate("approval", {"ok": True}), _filed_under(), FakeResult())
    abandoned = FakeOrm(
        _gate(Job.DEFECT_GATE_KIND, {"choice": Defect.DEFECT_ABANDON}), _filed_under()
    )

    for orm in (moved_on, abandoned):
        gates = PostgresHumanGateRepository(
            orm,  # type: ignore[arg-type]
            appender=_Appender(),  # type: ignore[arg-type]
            dispatch_writer=writer,  # type: ignore[arg-type]
        )
        await gates.answer(PID, answer={}, answered_by="adam", request_id="r")

    assert writer.written == []
    assert "cancelled" in str(abandoned.connection.statements[-1].compile().params)  # type: ignore[attr-defined]
