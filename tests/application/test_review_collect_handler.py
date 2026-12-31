# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from collections.abc import Mapping
from dataclasses import replace
from datetime import UTC, datetime
from uuid import uuid4

from tests.fakes.ledger import LedgerViews
from tests.fakes.ledger_repository import InMemoryLedgerRepository
from tests.fakes.queue import FakeHumanGateRepository, FakeJobRepository
from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.models.failure import Failure
from vibey.application.engine.models.park import Park
from vibey.application.engine.models.queue import Queue
from vibey.application.engine.models.success import Success
from vibey.application.engine.services.interfaces.clock_interface import ClockInterface
from vibey.application.engine.services.review_collect_handler import ReviewCollectHandler
from vibey.domain.engine.models.effort import Effort
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.failure_class import FailureClass
from vibey.domain.engine.models.job_state import JobState
from vibey.domain.engine.models.ledger_event import LedgerEvent
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.provenance import Provenance
from vibey.domain.engine.services.projections import Projections

NOW = datetime(2026, 8, 15, tzinfo=UTC)


class FixedClock(ClockInterface):
    def now(self) -> datetime:
        return NOW


def _make_job(
    *,
    kind: str = "review.collect",
    phase: Phase = Phase.REVIEW,
) -> JobRecord:
    return JobRecord(
        id=uuid4(),
        project_id=uuid4(),
        cycle=1,
        phase=phase,
        kind=kind,
        state=JobState.READY,
        priority=0,
        work_item_id=None,
        payload={},
        requirement={"effort": Effort.HIGH.name.lower()},
        idempotency_key=f"key-{uuid4()}",
        attempts=0,
        max_attempts=7,
        run_after=NOW,
        lease_owner=None,
        lease_expires_at=None,
        assigned_engine=None,
        last_error=None,
        created_at=NOW,
        updated_at=NOW,
    )


def _handler(
    ledger: InMemoryLedgerRepository, jobs: FakeJobRepository
) -> tuple[ReviewCollectHandler, FakeHumanGateRepository]:
    gates = FakeHumanGateRepository(store=jobs.store)
    handler = ReviewCollectHandler(
        ledger=LedgerViews.review(ledger), gates=gates, jobs=jobs, clock=FixedClock()
    )
    return handler, gates


async def _answered(
    handler: ReviewCollectHandler,
    gates: FakeHumanGateRepository,
    job: JobRecord,
    answer: Mapping[str, object],
) -> Queue.Outcome:
    """Parks the job on its gate, answers the gate, and runs the job again."""
    assert isinstance(await handler.handle(job), Park)
    await gates.answer(gates.raised[-1].gate_id, answer=answer, answered_by="tester")
    return await handler.handle(job)


def _findings(ledger: InMemoryLedgerRepository) -> list[Mapping[str, object]]:
    return [event.payload for event in ledger.events if event.kind is EventKind.FINDING_RAISED]


async def test_review_collect_handler_rejects_wrong_kind() -> None:
    handler, _ = _handler(InMemoryLedgerRepository(None), FakeJobRepository())
    outcome = await handler.handle(_make_job(kind="review.demo"))
    assert isinstance(outcome, Failure)
    assert outcome.failure_class == FailureClass.VIBEY


async def test_review_collect_handler_parks_if_no_answer() -> None:
    handler, gates = _handler(InMemoryLedgerRepository(None), FakeJobRepository())
    job = _make_job()
    # 1. No gate yet -> raises and parks
    outcome1 = await handler.handle(job)
    assert isinstance(outcome1, Park)
    # 2. Gate exists but answer is None -> parks, raising no second gate
    outcome2 = await handler.handle(job)
    assert isinstance(outcome2, Park)
    assert len(gates.raised) == 1


async def test_review_collect_handler_accept_enqueues_triage() -> None:
    jobs = FakeJobRepository()
    handler, gates = _handler(InMemoryLedgerRepository(None), jobs)
    outcome = await _answered(handler, gates, _make_job(), {"verdict": "accept"})
    assert isinstance(outcome, Success)

    assert [record.kind for record, _ in jobs.rows()] == ["review.triage"]


async def test_review_collect_handler_cancel_records_and_succeeds() -> None:
    handler, gates = _handler(InMemoryLedgerRepository(None), FakeJobRepository())
    outcome = await _answered(handler, gates, _make_job(), {"verdict": "cancel"})
    assert isinstance(outcome, Success)
    assert outcome.result.get("verdict") == "cancel"


async def test_review_collect_handler_turns_free_text_changes_into_finding_events() -> None:
    jobs = FakeJobRepository()
    ledger = InMemoryLedgerRepository(None)
    handler, gates = _handler(ledger, jobs)
    outcome = await _answered(
        handler,
        gates,
        _make_job(),
        {
            "verdict": "changes",
            "feedback": ["Button padding is too small", "Search should be case-insensitive"],
        },
    )
    assert isinstance(outcome, Success)

    findings = _findings(ledger)
    assert len(findings) == 2
    assert "Button padding is too small" in [f["text"] for f in findings]
    assert "Search should be case-insensitive" in [f["text"] for f in findings]

    # Enqueues review.triage
    assert [record.kind for record, _ in jobs.rows()] == ["review.triage"]


async def _finding_ids(job: JobRecord, feedback: list[str]) -> list[str]:
    ledger = InMemoryLedgerRepository(None)
    handler, gates = _handler(ledger, FakeJobRepository())
    await _answered(handler, gates, job, {"verdict": "changes", "feedback": feedback})
    return [str(payload["finding_id"]) for payload in _findings(ledger)]


async def test_requested_changes_get_distinct_finding_ids() -> None:
    ids = await _finding_ids(_make_job(), ["one", "two", "three"])
    assert len(ids) == 3 and len(set(ids)) == 3


async def test_the_same_job_handled_twice_mints_the_same_finding_ids() -> None:
    job = _make_job()
    assert await _finding_ids(job, ["one", "two"]) == await _finding_ids(job, ["one", "two"])


async def test_two_different_jobs_mint_different_finding_ids() -> None:
    first = await _finding_ids(_make_job(), ["one"])
    second = await _finding_ids(_make_job(), ["one"])
    assert first != second


async def test_review_collect_handler_answers_why_questions_from_ledger() -> None:
    job = _make_job()
    events = (
        LedgerEvent(
            event_id=uuid4(),
            project_id=job.project_id,
            cycle=1,
            phase=Phase.DESIGN,
            seq=1,
            kind=EventKind.DECISION_RECORDED,
            engine_id=EngineId.CLAUDELOOP,
            job_id=uuid4(),
            causation_id=None,
            correlation_id=uuid4(),
            provenance=Provenance.TRUSTED,
            produced_at=NOW,
            payload={
                "decision_id": "dec-10",
                "title": "Use SQLite",
                "choice": "sqlite",
                "rationale": "Offline-first local file storage.",
            },
            digest="abc",
        ),
    )
    handler, gates = _handler(InMemoryLedgerRepository(stored=events), FakeJobRepository())
    outcome = await _answered(handler, gates, job, {"question": "Why did you use sqlite?"})
    assert isinstance(outcome, Success)
    assert "dec-10" in str(outcome.result.get("answer"))
    assert "Offline-first local file storage" in str(outcome.result.get("answer"))


async def test_accepting_closes_the_changes_asked_for_earlier() -> None:
    """Nothing else closes a person's request, so an accepted project looped back into BUILD
    until max_cycles."""
    ledger = InMemoryLedgerRepository(None)
    first = _make_job()
    handler, gates = _handler(ledger, FakeJobRepository())
    await _answered(handler, gates, first, {"verdict": "changes", "feedback": ["Greet by name"]})
    (asked,) = _findings(ledger)

    second = replace(_make_job(), project_id=first.project_id, cycle=2)
    handler, gates = _handler(ledger, FakeJobRepository())
    await _answered(handler, gates, second, {"verdict": "accept"})

    deltas = Projections.build_deltas(await ledger.all_for_project(first.project_id))
    assert [(f.finding_id, f.resolved) for f in deltas.findings] == [(asked["finding_id"], True)]


async def test_accepting_leaves_a_check_failure_open() -> None:
    """A person's verdict does not make a failing check pass."""
    ledger = InMemoryLedgerRepository(None)
    job = _make_job()
    await LedgerViews.review(ledger).append_event(
        project_id=job.project_id,
        cycle=1,
        job_id=job.id,
        kind=EventKind.FINDING_RAISED,
        payload={"finding_id": "f_auto_1", "text": "lint failed", "automated": True},
    )
    handler, gates = _handler(ledger, FakeJobRepository())

    await _answered(handler, gates, job, {"verdict": "accept"})

    (finding,) = Projections.build_deltas(await ledger.all_for_project(job.project_id)).findings
    assert not finding.resolved


async def test_a_change_already_closed_is_not_closed_again() -> None:
    ledger = InMemoryLedgerRepository(None)
    first = _make_job()
    handler, gates = _handler(ledger, FakeJobRepository())
    await _answered(handler, gates, first, {"verdict": "changes", "feedback": ["Greet by name"]})

    for cycle in (2, 3):
        later = replace(_make_job(), project_id=first.project_id, cycle=cycle)
        handler, gates = _handler(ledger, FakeJobRepository())
        await _answered(handler, gates, later, {"verdict": "accept"})

    assert [e.kind for e in ledger.events].count(EventKind.FINDING_RESOLVED) == 1
