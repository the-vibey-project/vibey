# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The queue presenter and `queue reap`'s own branches, which need no database."""

import asyncio
import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

import pytest
import typer

from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.contracts.queue_entry import QueueEntry
from vibey.application.engine.services.queue_reap_report import QueueReapReport
from vibey.cli.engine.services.queue_command import QueueCommand
from vibey.cli.engine.services.queue_presenter import QueuePresenter
from vibey.cli.engine.services.queue_support import QueueSupport
from vibey.domain.engine.models.job_state import JobState
from vibey.domain.engine.models.moved_job import MovedJob
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.policy_outcome import PolicyOutcome
from vibey.domain.engine.models.priority_action import PriorityAction
from vibey.domain.engine.models.priority_change import PriorityChange
from vibey.domain.engine.models.reap_action import ReapAction
from vibey.domain.engine.models.reap_condition import ReapCondition
from vibey.domain.engine.services.reap_verdict import ReapVerdict

PROJECT = UUID("6f1c2a4e-0000-4000-8000-000000000000")


def test_the_presenter_names_jobs_already_ahead_and_a_job_now_bumped_by_name() -> None:
    kept, target = UUID(int=1), UUID(int=3)
    change = PriorityChange(
        action=PriorityAction.BUMP,
        requested_by="operator:adam",
        target=target,
        moved=(MovedJob(job_id=target, bump_seq=4, previous=None),),
        kept=(kept,),
    )
    lines = QueuePresenter().change(change)
    assert any(str(kept) in line and "already bumped" in line for line in lines)
    named = PriorityChange(
        action=PriorityAction.BUMP,
        requested_by="operator:adam",
        target=target,
        moved=(),
        named=True,
    )
    assert "now bumped by name" in "\n".join(QueuePresenter().change(named))
    document = json.loads(QueuePresenter().change_json(change))
    assert document["kept"] == [str(kept)] and document["by"] == "operator:adam"


def test_the_presenter_counts_what_a_job_waits_on() -> None:
    now = datetime.now(UTC)
    job = JobRecord(
        id=UUID(int=9),
        project_id=UUID(int=8),
        cycle=1,
        phase=Phase.BUILD,
        kind="build.implement",
        state=JobState.READY,
        priority=0,
        work_item_id=None,
        payload={},
        requirement={},
        idempotency_key="k",
        attempts=0,
        max_attempts=7,
        run_after=now,
        lease_owner=None,
        lease_expires_at=None,
        assigned_engine=None,
        last_error=None,
        created_at=now,
        updated_at=now,
    )
    (line, summary) = QueuePresenter().entries(
        [QueueEntry(job=job, waiting_on=(UUID(int=1), UUID(int=2)))]
    )
    assert line.endswith("(waits on 2 jobs)")
    assert summary.startswith("1 unfinished job, 0 bumped")


def test_a_row_this_vibey_cannot_claim_is_marked_and_given_no_place() -> None:
    from vibey.domain.engine.models.unrecognized_job_state import UnrecognizedJobState
    from vibey.domain.engine.models.unrecognized_phase import UnrecognizedPhase

    now = datetime.now(UTC)

    def record(n: int, **overrides: object) -> JobRecord:
        fields: dict[str, object] = {
            "id": UUID(int=n),
            "project_id": UUID(int=8),
            "cycle": 1,
            "phase": Phase.BUILD,
            "kind": "build.implement",
            "state": JobState.READY,
            "priority": 0,
            "work_item_id": None,
            "payload": {},
            "requirement": {},
            "idempotency_key": f"k{n}",
            "attempts": 0,
            "max_attempts": 7,
            "run_after": now,
            "lease_owner": None,
            "lease_expires_at": None,
            "assigned_engine": None,
            "last_error": None,
            "created_at": now,
            "updated_at": now,
        }
        fields.update(overrides)
        return JobRecord(**fields)  # type: ignore[arg-type]

    entries = [
        QueueEntry(job=record(1)),
        QueueEntry(job=record(2, phase=UnrecognizedPhase("triage"))),
        QueueEntry(job=record(3, state=UnrecognizedJobState("quarantined"))),
        QueueEntry(job=record(4)),
    ]
    lines = QueuePresenter().entries(entries)
    assert lines[0].split()[0] == "1"
    assert lines[1].split()[0] == "-" and "not claimable by this vibey: phase 'triage'" in lines[1]
    assert lines[2].split()[0] == "-" and "state 'quarantined'" in lines[2]
    assert lines[3].split()[0] == "2"
    jobs = json.loads(QueuePresenter().entries_json(UUID(int=8), entries))["jobs"]
    assert [j["position"] for j in jobs] == [1, None, None, 2]
    assert [j["claimable_here"] for j in jobs] == [True, False, False, True]


def test_the_presenter_says_what_a_request_swept_and_what_it_left() -> None:
    target, gone, left = UUID(int=3), UUID(int=1), UUID(int=2)
    change = PriorityChange(
        action=PriorityAction.UNBUMP,
        requested_by="operator:adam",
        target=target,
        moved=(),
        note="it is not bumped; nothing moved",
        swept=(MovedJob(job_id=gone, bump_seq=None, previous=4),),
        skipped=(left,),
    )
    lines = QueuePresenter().change(change)
    assert lines[0].startswith(f"job {target}: it is not bumped")
    assert any(str(gone) in line and "no longer needed" in line for line in lines)
    assert any(str(left) in line and "cannot write" in line for line in lines)
    document = json.loads(QueuePresenter().change_json(change))
    assert document["swept"] == [{"job_id": str(gone), "bump_seq": None, "previous": 4}]
    assert document["skipped"] == [str(left)]


@dataclass
class _Projects:
    async def get_latest(self) -> Any:
        return type("P", (), {"project_id": PROJECT})()

    async def get(self, project_id: UUID) -> Any:
        return None


@dataclass
class _Reaper:
    report: QueueReapReport

    async def run(self, project_id: UUID, *, dry_run: bool = False, leases: bool = True) -> Any:
        return self.report

    async def run_if_due(self, project_id: UUID) -> Any:
        return None


def _command(reaper: _Reaper) -> QueueCommand:
    @asynccontextmanager
    async def open_app() -> AsyncIterator[Any]:
        yield type("R", (), {"projects": _Projects(), "queue_reaper": reaper})()

    return QueueCommand(open_app=open_app)


def test_a_pass_that_could_not_read_a_source_exits_1(capsys: pytest.CaptureFixture[str]) -> None:
    report = QueueReapReport(project_id=PROJECT, dry_run=False, unreadable=("broker queues: x",))
    with pytest.raises(typer.Exit) as caught:
        asyncio.run(_command(_Reaper(report)).reap(None, dry_run=False, as_json=False))
    assert caught.value.exit_code == 1
    assert "UNREAD: broker queues: x" in capsys.readouterr().out


def test_the_presenter_shows_what_is_stuck_the_policy_and_the_notes() -> None:
    stuck = ReapVerdict(
        subject="celery",
        queue="celery",
        condition=ReapCondition.STALE_READY,
        measured=1_000.0,
        threshold=900.0,
        unit="seconds ready with no consumer",
        action=ReapAction.SURFACE,
    )
    report = QueueReapReport(
        project_id=PROJECT,
        dry_run=False,
        surfaced=(stuck,),
        policy=PolicyOutcome(policy="vibey-reap", verified=False, detail="refused"),
        notes=("a note",),
        cleared=(stuck.cleared(),),
    )
    lines = QueueSupport.queue_presenter().reap(report)
    assert lines[0] == f"queue reap for project {PROJECT}"
    assert "reaped: nothing" in lines
    assert "stuck, surfaced, nothing moved:" in lines
    assert (
        "  surface     stale_ready    celery on celery: 1000 seconds ready with no consumer "
        "(threshold 900)"
    ) in lines
    assert "broker policy 'vibey-reap': NOT VERIFIED (refused)" in lines
    assert "note: a note" in lines
    assert "no longer stuck, closed on the ledger:" in lines
    assert (
        "  cleared     stale_ready    celery on celery: 0 seconds ready with no consumer "
        "(threshold 900)"
    ) in lines
    verified = QueueReapReport(
        project_id=PROJECT,
        dry_run=False,
        policy=PolicyOutcome(policy="vibey-reap", verified=True, detail="already in force"),
    )
    assert (
        "broker policy 'vibey-reap': verified (already in force)"
        in QueueSupport.queue_presenter().reap(verified)
    )
    body = json.loads(QueueSupport.queue_presenter().reap_json(report))
    assert body["ok"] is False
    assert body["policy"] == {"name": "vibey-reap", "verified": False, "detail": "refused"}
    assert body["surfaced"][0]["condition"] == "stale_ready"
    assert body["cleared"][0]["action"] == "cleared"
    assert json.loads(QueueSupport.queue_presenter().reap_json(verified))["ok"] is True
    no_policy = QueueReapReport(project_id=PROJECT, dry_run=True)
    assert json.loads(QueueSupport.queue_presenter().reap_json(no_policy))["policy"] is None
