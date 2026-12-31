# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
import asyncio
import logging
from collections.abc import Collection, Mapping, Sequence
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest

from tests.application.fakes import FakeHumanGateRepository, FakeJobRepository, make_job
from tests.fakes.observability import (
    LogLine,
    RecordingLogger,
    RecordingLogScope,
    RecordingNotificationSink,
)
from vibey.application.engine.contracts.human_gate_record import HumanGateRecord
from vibey.application.engine.contracts.human_gate_request import HumanGateRequest
from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.models.capacity_deferred import CapacityDeferred
from vibey.application.engine.models.defer import Defer
from vibey.application.engine.models.failure import Failure
from vibey.application.engine.models.no_usable_engine import NoUsableEngine
from vibey.application.engine.models.park import Park
from vibey.application.engine.models.queue import Queue
from vibey.application.engine.models.success import Success
from vibey.application.engine.services.interfaces.worker_loop_interface import WorkerLoopInterface
from vibey.application.engine.services.worker_loop import WorkerLoop
from vibey.domain.engine.models.failure_class import FailureClass
from vibey.domain.engine.models.job_state import JobState
from vibey.domain.engine.models.model_answer_rejected import ModelAnswerRejected
from vibey.domain.engine.models.output_budget_exhausted import OutputBudgetExhausted
from vibey.domain.engine.services.delivery_correlation import DeliveryCorrelation
from vibey.infrastructure.engine.services.telemetry_metrics import TelemetryMetrics
from vibey.infrastructure.engine.services.telemetry_tracer import TelemetryTracer

PROJECT_ID = uuid4()


class _FixedHandler:
    def __init__(self, outcome: Queue.Outcome | Exception) -> None:
        self._outcome = outcome
        self.received: JobRecord | None = None

    async def handle(self, job: JobRecord) -> Queue.Outcome:
        self.received = job
        if isinstance(self._outcome, Exception):
            raise self._outcome
        return self._outcome


class _SlowHandler:
    def __init__(self, delay: float, outcome: Queue.Outcome) -> None:
        self._delay = delay
        self._outcome = outcome

    async def handle(self, job: JobRecord) -> Queue.Outcome:
        await asyncio.sleep(self._delay)
        return self._outcome


def test_the_worker_loop_satisfies_its_declared_seam() -> None:
    """ADR-0016: the class and its interface stay in step."""
    loop = WorkerLoop(
        jobs=FakeJobRepository([]),
        gates=FakeHumanGateRepository(),
        handler=_FixedHandler(Success()),
        owner="w1",
    )

    assert isinstance(loop, WorkerLoopInterface)


async def test_run_once_returns_false_when_nothing_claimable() -> None:
    jobs = FakeJobRepository([])
    gates = FakeHumanGateRepository()
    loop = WorkerLoop(jobs=jobs, gates=gates, handler=_FixedHandler(Success()), owner="w1")

    claimed = await loop.run_once(PROJECT_ID)

    assert claimed is False


async def test_success_outcome_acks_the_job() -> None:
    job = make_job(PROJECT_ID)
    jobs = FakeJobRepository([job])
    gates = FakeHumanGateRepository()
    handler = _FixedHandler(Success())
    loop = WorkerLoop(jobs=jobs, gates=gates, handler=handler, owner="w1")

    claimed = await loop.run_once(PROJECT_ID)

    assert claimed is True
    assert handler.received is not None
    assert handler.received.id == job.id
    record = await jobs.get(job.id)
    assert record is not None
    assert record.state is JobState.SUCCEEDED


async def test_failure_outcome_nacks_with_class_and_detail() -> None:
    job = make_job(PROJECT_ID)
    jobs = FakeJobRepository([job])
    gates = FakeHumanGateRepository()
    handler = _FixedHandler(Failure(FailureClass.WORK, "assertion failed"))
    loop = WorkerLoop(jobs=jobs, gates=gates, handler=handler, owner="w1")

    await loop.run_once(PROJECT_ID)

    record = await jobs.get(job.id)
    assert record is not None
    assert record.state is JobState.READY
    assert record.last_error == {"class": "work", "detail": "assertion failed"}


async def test_exhausted_attempts_park_with_a_grant_instead_of_failing() -> None:
    """ADR-0024: a bounded ladder ends in a park that can grant more. The
    attempt bound used to end in `nack`'s state='failed' with no gate row at
    all -- the work item stopped and nobody was asked."""
    job = make_job(PROJECT_ID, max_attempts=1)
    jobs = FakeJobRepository([job])
    gates = FakeHumanGateRepository()
    handler = _FixedHandler(Failure(FailureClass.WORK, "boom"))
    loop = WorkerLoop(jobs=jobs, gates=gates, handler=handler, owner="w1")

    await loop.run_once(PROJECT_ID)

    record = await jobs.get(job.id)
    assert record is not None
    assert record.state is JobState.AWAITING_HUMAN
    assert jobs.calls[-1] == "park"
    assert "nack" not in jobs.calls

    assert len(gates.raised) == 1
    gate = gates.raised[0]
    assert gate.kind == "attempts_exhausted"
    assert gate.job_id == job.id
    # The park advertises the number to type, and says what actually broke.
    assert '{"max_attempts": 4}' in gate.prompt
    assert "boom" in gate.prompt


async def test_exhaustion_park_advertises_the_configured_grant_step() -> None:
    """The step is a key, not a literal (ADR-0018)."""
    job = make_job(PROJECT_ID, max_attempts=2)
    jobs = FakeJobRepository([job])
    gates = FakeHumanGateRepository()
    loop = WorkerLoop(
        jobs=jobs,
        gates=gates,
        handler=_FixedHandler(Failure(FailureClass.WORK, "boom")),
        owner="w1",
        attempts_grant_step=10,
    )

    # Burn the first attempt (a plain nack), then trip the bound.
    await loop.run_once(PROJECT_ID)
    # A nack schedules the retry after a backoff (as in Postgres); let it pass.
    jobs.make_all_due()
    await loop.run_once(PROJECT_ID)

    assert '{"max_attempts": 12}' in gates.raised[0].prompt


async def test_an_answered_grant_widens_the_bound_and_retries() -> None:
    """Without widening the row, the grant would be spent immediately: the
    repository decides 'failed' from the row's own max_attempts."""
    job = make_job(PROJECT_ID, max_attempts=1)
    jobs = FakeJobRepository([job])
    gates = FakeHumanGateRepository()
    raised = await gates.raise_gate(
        PROJECT_ID, job.id, HumanGateRequest(kind="attempts_exhausted", prompt="more?")
    )
    await gates.answer(raised.gate_id, answer={"max_attempts": 3}, answered_by="adam")
    loop = WorkerLoop(
        jobs=jobs,
        gates=gates,
        handler=_FixedHandler(Failure(FailureClass.WORK, "boom")),
        owner="w1",
    )

    await loop.run_once(PROJECT_ID)

    record = await jobs.get(job.id)
    assert record is not None
    assert record.max_attempts == 3
    assert record.state is JobState.READY
    assert "grant_attempts" in jobs.calls
    assert jobs.calls[-1] == "nack"


async def test_an_answer_without_the_grant_key_parks_again() -> None:
    """A human who fixed the item by hand answers anything; that buys the one
    retry the un-park gives, not a wider bound."""
    job = make_job(PROJECT_ID, max_attempts=1)
    jobs = FakeJobRepository([job])
    gates = FakeHumanGateRepository()
    raised = await gates.raise_gate(
        PROJECT_ID, job.id, HumanGateRequest(kind="attempts_exhausted", prompt="more?")
    )
    await gates.answer(raised.gate_id, answer={"resolution": "fixed by hand"}, answered_by="adam")
    loop = WorkerLoop(
        jobs=jobs,
        gates=gates,
        handler=_FixedHandler(Failure(FailureClass.WORK, "boom")),
        owner="w1",
    )

    await loop.run_once(PROJECT_ID)

    record = await jobs.get(job.id)
    assert record is not None
    assert record.state is JobState.AWAITING_HUMAN
    assert "grant_attempts" not in jobs.calls
    # The answered gate must not suppress the fresh one, or the human is left
    # with nothing to answer.
    assert len(gates.raised) == 2


async def test_a_grant_no_wider_than_the_current_bound_parks_again() -> None:
    job = make_job(PROJECT_ID, max_attempts=1)
    jobs = FakeJobRepository([job])
    gates = FakeHumanGateRepository()
    raised = await gates.raise_gate(
        PROJECT_ID, job.id, HumanGateRequest(kind="attempts_exhausted", prompt="more?")
    )
    await gates.answer(raised.gate_id, answer={"max_attempts": 1}, answered_by="adam")
    loop = WorkerLoop(
        jobs=jobs,
        gates=gates,
        handler=_FixedHandler(Failure(FailureClass.WORK, "boom")),
        owner="w1",
    )

    await loop.run_once(PROJECT_ID)

    record = await jobs.get(job.id)
    assert record is not None
    assert record.state is JobState.AWAITING_HUMAN
    assert record.max_attempts == 1
    assert "grant_attempts" not in jobs.calls


async def test_exhaustion_does_not_duplicate_an_unanswered_gate() -> None:
    """A gate already open on this job is the one the human will answer;
    a second would leave the duplicate latest_for_job returns forever."""
    job = make_job(PROJECT_ID, max_attempts=1)
    jobs = FakeJobRepository([job])
    gates = FakeHumanGateRepository()
    await gates.raise_gate(
        PROJECT_ID, job.id, HumanGateRequest(kind="attempts_exhausted", prompt="more?")
    )
    loop = WorkerLoop(
        jobs=jobs,
        gates=gates,
        handler=_FixedHandler(Failure(FailureClass.WORK, "boom")),
        owner="w1",
    )

    await loop.run_once(PROJECT_ID)

    assert len(gates.raised) == 1
    record = await jobs.get(job.id)
    assert record is not None
    assert record.state is JobState.AWAITING_HUMAN


async def test_handler_exception_becomes_a_vibey_class_failure() -> None:
    job = make_job(PROJECT_ID)
    jobs = FakeJobRepository([job])
    gates = FakeHumanGateRepository()
    handler = _FixedHandler(RuntimeError("unexpected"))
    loop = WorkerLoop(jobs=jobs, gates=gates, handler=handler, owner="w1")

    await loop.run_once(PROJECT_ID)

    record = await jobs.get(job.id)
    assert record is not None
    assert record.last_error == {"class": "vibey", "detail": "unexpected"}


@pytest.mark.parametrize(
    ("error", "failure_class"),
    [
        (OutputBudgetExhausted("m", output_tokens=4096, context_tokens=8192), "capacity"),
        (ModelAnswerRejected("DESIGN question batch", ("missing question_id",)), "engine"),
    ],
)
async def test_a_classified_failure_is_recorded_as_its_own_class(
    error: Exception, failure_class: str
) -> None:
    """A cause known where it is raised is not reported as vibey's own bug."""
    job = make_job(PROJECT_ID)
    jobs = FakeJobRepository([job])
    loop = WorkerLoop(
        jobs=jobs, gates=FakeHumanGateRepository(), handler=_FixedHandler(error), owner="w1"
    )

    await loop.run_once(PROJECT_ID)

    record = await jobs.get(job.id)
    assert record is not None
    assert record.last_error == {"class": failure_class, "detail": str(error)}
    assert record.attempts == job.attempts + 1  # bounded: it spends an attempt


async def test_capacity_exception_defers_without_consuming_an_attempt() -> None:
    job = make_job(PROJECT_ID, attempts=2)
    jobs = FakeJobRepository([job])
    retry_at = datetime(2026, 8, 14, 20, 10, tzinfo=UTC)
    loop = WorkerLoop(
        jobs=jobs,
        gates=FakeHumanGateRepository(),
        handler=_FixedHandler(CapacityDeferred(retry_at, "five-hour window exhausted")),
        owner="w1",
    )

    await loop.run_once(PROJECT_ID)

    record = await jobs.get(job.id)
    assert record is not None
    assert record.state is JobState.READY
    assert record.attempts == 2
    assert record.run_after == retry_at
    assert record.last_error == {
        "class": "capacity",
        "detail": "five-hour window exhausted",
    }


async def test_park_outcome_raises_the_gate_before_parking_the_job() -> None:
    job = make_job(PROJECT_ID)
    jobs = FakeJobRepository([job])
    gates = FakeHumanGateRepository()
    request = HumanGateRequest(kind="approval", prompt="proceed?")
    handler = _FixedHandler(Park(request))
    loop = WorkerLoop(jobs=jobs, gates=gates, handler=handler, owner="w1")

    await loop.run_once(PROJECT_ID)

    assert gates.calls == ["raise_gate"]
    assert jobs.calls[-1] == "park"
    assert gates.raised[0].job_id == job.id
    assert gates.raised[0].prompt == "proceed?"

    record = await jobs.get(job.id)
    assert record is not None
    assert record.state is JobState.AWAITING_HUMAN


@pytest.mark.parametrize(
    ("kind", "expected_notification"),
    [
        ("approval", "human_gate_raised"),
        ("budget_exhausted", "budget_exceeded"),
    ],
)
async def test_new_gates_are_sent_to_the_configured_notification_sink(
    kind: str, expected_notification: str
) -> None:
    job = make_job(PROJECT_ID)
    jobs = FakeJobRepository([job])
    gates = FakeHumanGateRepository()
    notifications = RecordingNotificationSink()
    loop = WorkerLoop(
        jobs=jobs,
        gates=gates,
        handler=_FixedHandler(Park(HumanGateRequest(kind=kind, prompt="answer me"))),
        owner="w1",
        notifications=notifications,  # type: ignore[arg-type]
        notification_config={"notifications": {"enabled": True}},
    )

    await loop.run_once(PROJECT_ID)

    assert len(notifications.sent) == 1
    assert notifications.sent[0].kind == expected_notification
    assert notifications.sent[0].message in {
        "A budget decision is needed to continue.",
        "Your response is needed to continue.",
    }
    assert notifications.sent[0].message != "answer me"
    assert notifications.sent[0].config == {"notifications": {"enabled": True}}
    assert notifications.sent[0].payload == {
        "gate_id": str(gates.raised[0].gate_id),
        "gate_kind": kind,
        "job_id": str(job.id),
        "notice": 0,
    }


async def test_notification_sink_failure_is_logged_without_losing_the_gate() -> None:
    class _FailingNotifications:
        async def notify(self, **kwargs: object) -> dict[str, object]:
            raise RuntimeError("channel unavailable")

    job = make_job(PROJECT_ID)
    jobs = FakeJobRepository([job])
    gates = FakeHumanGateRepository()
    logger = RecordingLogger()
    loop = WorkerLoop(
        jobs=jobs,
        gates=gates,
        handler=_FixedHandler(Park(HumanGateRequest(kind="approval", prompt="answer me"))),
        owner="w1",
        logger=logger,
        notifications=_FailingNotifications(),  # type: ignore[arg-type]
        notification_config={"notifications": {"enabled": True}},
    )

    await loop.run_once(PROJECT_ID)

    assert len(gates.raised) == 1
    assert [(line.level, line.event) for line in logger.lines] == [
        ("warning", "gate.notice_undeliverable")
    ]
    assert logger.lines[0].fields["notification_kind"] == "human_gate_raised"
    assert logger.lines[0].fields["reason"] == "failed"
    assert logger.lines[0].fields["error"] == "RuntimeError('channel unavailable')"


async def test_notification_sink_false_delivery_is_logged_without_losing_the_gate() -> None:
    class _FailedNotifications:
        async def notify(self, **kwargs: object) -> dict[str, object]:
            return {"enabled": True, "webhooks": [False]}

    job = make_job(PROJECT_ID)
    jobs = FakeJobRepository([job])
    gates = FakeHumanGateRepository()
    logger = RecordingLogger()
    loop = WorkerLoop(
        jobs=jobs,
        gates=gates,
        handler=_FixedHandler(Park(HumanGateRequest(kind="approval", prompt="answer me"))),
        owner="w1",
        logger=logger,
        notifications=_FailedNotifications(),  # type: ignore[arg-type]
        notification_config={
            "notifications": {"enabled": True, "webhooks": [{"url": "https://example.test/hook"}]}
        },
    )

    await loop.run_once(PROJECT_ID)

    assert len(gates.raised) == 1
    assert [(line.level, line.event) for line in logger.lines] == [
        ("warning", "gate.notice_undeliverable")
    ]
    assert logger.lines[0].fields["error"] == "webhook delivery returned false"


async def test_worker_records_queue_phase_and_job_telemetry() -> None:
    job = make_job(PROJECT_ID)
    jobs = FakeJobRepository([job])
    tracer = TelemetryTracer()
    metrics = TelemetryMetrics()
    loop = WorkerLoop(
        jobs=jobs,
        gates=FakeHumanGateRepository(),
        handler=_FixedHandler(Success()),
        owner="w1",
        tracer=tracer,
        metrics=metrics,
    )

    await loop.run_once(PROJECT_ID)

    exported = metrics.export_metrics(PROJECT_ID)
    assert list(exported["queue_latencies"]) == ["build.implement"]
    assert list(exported["phase_durations"]) == ["build"]
    assert [span.name for span in tracer.get_finished_spans()] == ["job:build.implement"]
    assert tracer.get_finished_spans()[0].attributes["outcome"] == "Success"


async def test_worker_heartbeats_during_a_long_running_handler() -> None:
    job = make_job(PROJECT_ID)
    jobs = FakeJobRepository([job])
    gates = FakeHumanGateRepository()
    handler = _SlowHandler(delay=0.05, outcome=Success())
    loop = WorkerLoop(
        jobs=jobs, gates=gates, handler=handler, owner="w1", lease=timedelta(seconds=0.03)
    )

    await loop.run_once(PROJECT_ID)

    assert jobs.calls.count("heartbeat") >= 1


async def test_heartbeat_task_is_cancelled_cleanly_after_settling() -> None:
    job = make_job(PROJECT_ID)
    jobs = FakeJobRepository([job])
    gates = FakeHumanGateRepository()
    handler = _FixedHandler(Success())
    loop = WorkerLoop(
        jobs=jobs, gates=gates, handler=handler, owner="w1", lease=timedelta(seconds=10)
    )

    # Should return promptly rather than waiting out the (long) heartbeat interval.
    claimed = await asyncio.wait_for(loop.run_once(PROJECT_ID), timeout=1.0)

    assert claimed is True
    assert [t for t in asyncio.all_tasks() if t is not asyncio.current_task()] == []


async def test_unknown_outcome_type_is_silently_ignored() -> None:
    """When _settle receives an outcome not matching any known type, the elif
    chain falls through without taking any action on the job."""

    class _UnknownOutcome:
        pass

    class _UnknownHandler:
        async def handle(self, job: JobRecord) -> object:
            return _UnknownOutcome()

    job = make_job(PROJECT_ID)
    jobs = FakeJobRepository([job])
    gates = FakeHumanGateRepository()
    loop = WorkerLoop(
        jobs=jobs,
        gates=gates,
        handler=_UnknownHandler(),  # type: ignore[arg-type]
        owner="w1",
    )

    await loop.run_once(PROJECT_ID)

    record = await jobs.get(job.id)
    assert record is not None
    assert record.state is JobState.LEASED


async def test_lease_for_kind_extends_the_lease_before_handling() -> None:
    """The kind isn't known until after the claim, so the loop claims at the
    short default and immediately heartbeats up to the kind's real lease."""
    job = make_job(PROJECT_ID)
    jobs = FakeJobRepository([job])
    gates = FakeHumanGateRepository()
    loop = WorkerLoop(
        jobs=jobs,
        gates=gates,
        handler=_FixedHandler(Success()),
        owner="w1",
        lease=timedelta(seconds=30),
        lease_for_kind=lambda kind: timedelta(hours=2),
    )

    claimed = await loop.run_once(PROJECT_ID)

    assert claimed is True
    # claim, then the immediate extension heartbeat, then ack
    assert jobs.calls[:2] == ["claim", "heartbeat"]
    record = await jobs.get(job.id)
    assert record is not None
    assert record.state is JobState.SUCCEEDED


async def test_lease_for_kind_matching_default_skips_the_extra_heartbeat() -> None:
    job = make_job(PROJECT_ID)
    jobs = FakeJobRepository([job])
    gates = FakeHumanGateRepository()
    loop = WorkerLoop(
        jobs=jobs,
        gates=gates,
        handler=_FixedHandler(Success()),
        owner="w1",
        lease=timedelta(seconds=30),
        lease_for_kind=lambda kind: timedelta(seconds=30),
    )

    await loop.run_once(PROJECT_ID)

    assert "heartbeat" not in jobs.calls


async def test_park_does_not_duplicate_a_handler_raised_gate() -> None:
    """Handlers like review.collect raise their gate themselves before
    returning Park; _settle raising again would leave a duplicate unanswered
    gate that latest_for_job returns forever, re-parking the job no matter
    what the human answered. The created record also carries the one
    notification opportunity back to the worker."""
    job = make_job(PROJECT_ID)
    jobs = FakeJobRepository([job])
    gates = FakeHumanGateRepository()
    notifications = RecordingNotificationSink()

    class _SelfRaisingHandler:
        async def handle(self, handled: JobRecord) -> Queue.Outcome:
            request = HumanGateRequest(kind="approval", prompt="ok?", options=("yes",))
            raised = await gates.raise_gate(handled.project_id, handled.id, request)
            return Park(request, gate=raised)

    loop = WorkerLoop(
        jobs=jobs,
        gates=gates,
        handler=_SelfRaisingHandler(),
        owner="w1",
        notifications=notifications,  # type: ignore[arg-type]
        notification_config={"notifications": {"enabled": True}},
    )

    await loop.run_once(PROJECT_ID)

    assert len(gates.raised) == 1
    assert len(notifications.sent) == 1


async def test_park_raises_a_fresh_gate_when_the_last_one_is_answered() -> None:
    """A staged interview parks again for its next question batch after the
    previous gate was answered -- the answered gate must not suppress the
    new raise."""
    job = make_job(PROJECT_ID)
    jobs = FakeJobRepository([job])
    gates = FakeHumanGateRepository()
    request = HumanGateRequest(kind="question", prompt="q-1?", options=())
    first = await gates.raise_gate(PROJECT_ID, job.id, request)
    await gates.answer(first.gate_id, answer={"answers": {"q-1": "a"}}, answered_by="t")

    loop = WorkerLoop(
        jobs=jobs,
        gates=gates,
        handler=_FixedHandler(Park(HumanGateRequest(kind="question", prompt="q-2?", options=()))),
        owner="w1",
    )

    await loop.run_once(PROJECT_ID)

    assert len(gates.raised) == 2


async def test_capacity_defer_is_logged_with_the_reason_and_the_retry_time() -> None:
    """The livelock this fixes was invisible: 0 failed, 0 parked, and a job
    quietly sliding its run_after. A defer has to say why, and until when."""
    job = replace(make_job(PROJECT_ID, attempts=2), work_item_id="WI-7")
    jobs = FakeJobRepository([job])
    retry_at = datetime(2026, 8, 14, 20, 10, tzinfo=UTC)
    logger = RecordingLogger()
    loop = WorkerLoop(
        jobs=jobs,
        gates=FakeHumanGateRepository(),
        handler=_FixedHandler(CapacityDeferred(retry_at, "no engine had capacity")),
        owner="w1",
        logger=logger,
    )

    await loop.run_once(PROJECT_ID)

    assert logger.lines == [
        LogLine(
            "warning",
            "job.deferred",
            {
                "job_id": str(job.id),
                "project_id": str(PROJECT_ID),
                "phase": "build",
                "kind": "build.implement",
                "work_item": "WI-7",
                "capacity": True,
                "reason": "no engine had capacity",
                "retry_at": retry_at.isoformat(),
            },
        )
    ]


async def test_non_capacity_defer_is_logged_at_info_not_warning() -> None:
    """Verify-repair waits are Defers too; logging every one of them at
    WARNING is how a warning stops being read at all."""
    job = make_job(PROJECT_ID)
    jobs = FakeJobRepository([job])
    retry_at = datetime(2026, 8, 14, 20, 10, tzinfo=UTC)
    logger = RecordingLogger()
    loop = WorkerLoop(
        jobs=jobs,
        gates=FakeHumanGateRepository(),
        handler=_FixedHandler(Defer(retry_at, "waiting on the repair window")),
        owner="w1",
        logger=logger,
    )

    await loop.run_once(PROJECT_ID)

    assert [(line.level, line.event) for line in logger.lines] == [("info", "job.deferred")]
    assert logger.lines[0].fields["capacity"] is False


async def test_a_defer_the_queue_refused_is_never_announced_as_one() -> None:
    """The announcement follows the transition; it does not precede it.

    `defer` returns False when the lease expired mid-handler and another worker
    claimed the row: nothing moved, and a `job.deferred` line would assert a
    `retry_at` the job never took. A reader chasing that line would find a
    run_after disagreeing with the log -- a false record, which is worse than the
    silence this whole block exists to end. The true thing is that this worker
    lost the job, and it is said at warning because the work it just did was
    discarded.
    """

    class LostLeaseJobRepository(FakeJobRepository):
        async def defer(self, job_id, *, owner, retry_at, error, keep_last_error=False) -> bool:
            self.calls.append("defer")
            return False

    job = make_job(PROJECT_ID)
    jobs = LostLeaseJobRepository([job])
    retry_at = datetime(2026, 8, 14, 20, 10, tzinfo=UTC)
    logger = RecordingLogger()
    loop = WorkerLoop(
        jobs=jobs,
        gates=FakeHumanGateRepository(),
        handler=_FixedHandler(CapacityDeferred(retry_at, "no engine had capacity")),
        owner="w1",
        logger=logger,
    )

    await loop.run_once(PROJECT_ID)

    assert [(line.level, line.event) for line in logger.lines] == [
        ("warning", "job.defer_rejected")
    ]
    assert "job.deferred" not in logger.events()
    assert logger.lines[0].fields["reason"] == "lease no longer held by this worker"
    # The transition was still attempted -- the guard is on the announcement.
    assert "defer" in jobs.calls


async def test_a_worker_with_no_injected_logger_still_speaks(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Until a composition root injects the structlog adapter, the default
    stdlib-backed logger is what keeps a deferring worker from looking idle."""
    job = make_job(PROJECT_ID)
    jobs = FakeJobRepository([job])
    retry_at = datetime(2026, 8, 14, 20, 10, tzinfo=UTC)
    loop = WorkerLoop(
        jobs=jobs,
        gates=FakeHumanGateRepository(),
        handler=_FixedHandler(CapacityDeferred(retry_at, "five-hour window exhausted")),
        owner="w1",
    )

    with caplog.at_level(logging.WARNING, logger="vibey.application.engine.models.worker"):
        await loop.run_once(PROJECT_ID)

    assert len(caplog.records) == 1
    message = caplog.records[0].getMessage()
    assert message.startswith("job.deferred ")
    assert "reason=five-hour window exhausted" in message
    assert f"retry_at={retry_at.isoformat()}" in message
    assert "owner=w1" in message


class _FlakyQueue(FakeJobRepository):
    """The shared fake, with the two ways a real queue lets a worker down (#211).

    ``beats`` scripts the first heartbeats, consumed in order: an exception is
    raised, as a pool timeout or a Postgres failover would; a bool is returned
    as-is. Once the script runs out the fake beats normally. ``refuse`` names
    the lease-guarded writes that report False, as Postgres does once this
    worker's lease has expired and the row is someone else's.
    """

    def __init__(
        self,
        jobs: list[JobRecord],
        *,
        beats: Sequence[bool | Exception] = (),
        refuse: Collection[str] = (),
    ) -> None:
        super().__init__(jobs)
        self._beats = list(beats)
        self._refuse = frozenset(refuse)

    def _refused(self, name: str) -> bool:
        if name not in self._refuse:
            return False
        self.calls.append(name)
        return True

    async def heartbeat(self, job_id: UUID, *, owner: str, lease: timedelta) -> bool:
        if not self._beats:
            return await super().heartbeat(job_id, owner=owner, lease=lease)
        self.calls.append("heartbeat")
        beat = self._beats.pop(0)
        if isinstance(beat, Exception):
            raise beat
        return beat

    async def ack(self, job_id: UUID, *, owner: str) -> bool:
        return False if self._refused("ack") else await super().ack(job_id, owner=owner)

    async def nack(self, job_id: UUID, *, owner: str, error: Mapping[str, object]) -> bool:
        if self._refused("nack"):
            return False
        return await super().nack(job_id, owner=owner, error=error)

    async def grant_attempts(self, job_id: UUID, *, owner: str, max_attempts: int) -> bool:
        if self._refused("grant_attempts"):
            return False
        return await super().grant_attempts(job_id, owner=owner, max_attempts=max_attempts)

    async def park(
        self, job_id: UUID, *, owner: str, error: Mapping[str, object] | None = None
    ) -> bool:
        return (
            False if self._refused("park") else await super().park(job_id, owner=owner, error=error)
        )


class _UntilBeaten:
    """Returns its outcome only once the loop has heartbeat ``beats`` times, so
    a test waits on the behaviour it asserts rather than on the wall clock."""

    def __init__(self, jobs: FakeJobRepository, *, beats: int, outcome: Queue.Outcome) -> None:
        self._jobs = jobs
        self._beats = beats
        self._outcome = outcome

    async def handle(self, job: JobRecord) -> Queue.Outcome:
        while self._jobs.calls.count("heartbeat") < self._beats:
            await asyncio.sleep(0.001)
        return self._outcome


def _fields(job: JobRecord) -> dict[str, object]:
    return {
        "job_id": str(job.id),
        "project_id": str(job.project_id),
        "phase": job.phase.value,
        "kind": job.kind,
    }


_LOST = "lease no longer held by this worker"
_SHORT_LEASE = timedelta(seconds=0.03)


async def test_a_heartbeat_that_raises_mid_handler_still_acks_the_finished_job() -> None:
    """#211: the heartbeat task used to die on the exception, and `run_once`
    re-raised it from its `finally` -- `_settle` never ran, a finished (paid)
    session was never acked, and the worker process went down with it."""
    job = make_job(PROJECT_ID)
    jobs = _FlakyQueue([job], beats=[ConnectionError("pool timeout")])
    logger = RecordingLogger()
    loop = WorkerLoop(
        jobs=jobs,
        gates=FakeHumanGateRepository(),
        handler=_UntilBeaten(jobs, beats=1, outcome=Success()),
        owner="w1",
        lease=_SHORT_LEASE,
        logger=logger,
    )

    claimed = await asyncio.wait_for(loop.run_once(PROJECT_ID), timeout=5.0)

    assert claimed is True
    record = await jobs.get(job.id)
    assert record is not None
    assert record.state is JobState.SUCCEEDED
    assert logger.lines == [
        LogLine(
            "warning",
            "job.heartbeat_failed",
            {**_fields(job), "error": repr(ConnectionError("pool timeout"))},
        )
    ]


async def test_a_heartbeat_that_fails_once_keeps_beating_after() -> None:
    """A failed beat is a transient: the loop logs it and carries on, so the
    lease is still kept alive once the database comes back."""
    job = make_job(PROJECT_ID)
    jobs = _FlakyQueue([job], beats=[TimeoutError()])
    logger = RecordingLogger()
    loop = WorkerLoop(
        jobs=jobs,
        gates=FakeHumanGateRepository(),
        handler=_UntilBeaten(jobs, beats=3, outcome=Success()),
        owner="w1",
        lease=_SHORT_LEASE,
        logger=logger,
    )

    await asyncio.wait_for(loop.run_once(PROJECT_ID), timeout=5.0)

    assert jobs.calls.count("heartbeat") >= 3
    assert [(line.level, line.event) for line in logger.lines] == [
        ("warning", "job.heartbeat_failed")
    ]
    record = await jobs.get(job.id)
    assert record is not None
    assert record.state is JobState.SUCCEEDED


async def test_a_refused_heartbeat_stops_beating_and_the_refused_ack_is_said() -> None:
    """A refused beat means the lease is gone: say so once and stop beating a
    row that may already be another worker's. The ack that follows is refused
    by the same guard, and that is said too -- not raised, which would kill
    the worker and every parallel drive loop in it."""
    job = make_job(PROJECT_ID)
    jobs = _FlakyQueue([job], beats=[False], refuse={"ack"})
    logger = RecordingLogger()

    class _OutlivesTheLease:
        async def handle(self, handled: JobRecord) -> Queue.Outcome:
            while "heartbeat" not in jobs.calls:
                await asyncio.sleep(0.001)
            # Ten more beat intervals: a loop that kept beating would show it.
            await asyncio.sleep(_SHORT_LEASE.total_seconds() / 3 * 10)
            return Success()

    loop = WorkerLoop(
        jobs=jobs,
        gates=FakeHumanGateRepository(),
        handler=_OutlivesTheLease(),
        owner="w1",
        lease=_SHORT_LEASE,
        logger=logger,
    )

    claimed = await asyncio.wait_for(loop.run_once(PROJECT_ID), timeout=5.0)

    assert claimed is True
    assert jobs.calls.count("heartbeat") == 1
    assert logger.lines == [
        LogLine("warning", "job.lease_lost", {**_fields(job), "reason": _LOST}),
        LogLine("warning", "job.ack_rejected", {**_fields(job), "reason": _LOST}),
    ]


async def test_the_heartbeat_loop_ends_on_its_own_once_the_lease_is_refused() -> None:
    """Stopping is the loop's own doing, not the cancellation's: it returns
    without ever being cancelled."""
    job = make_job(PROJECT_ID)
    jobs = _FlakyQueue([job], beats=[True, False])
    loop = WorkerLoop(
        jobs=jobs,
        gates=FakeHumanGateRepository(),
        handler=_FixedHandler(Success()),
        owner="w1",
        logger=RecordingLogger(),
    )

    await asyncio.wait_for(loop._heartbeat_forever(job, lease=_SHORT_LEASE), timeout=5.0)

    assert jobs.calls == ["heartbeat", "heartbeat"]


async def test_a_nack_the_queue_refused_is_said_not_raised() -> None:
    job = make_job(PROJECT_ID)
    jobs = _FlakyQueue([job], refuse={"nack"})
    logger = RecordingLogger()
    loop = WorkerLoop(
        jobs=jobs,
        gates=FakeHumanGateRepository(),
        handler=_FixedHandler(Failure(FailureClass.WORK, "boom")),
        owner="w1",
        logger=logger,
    )

    claimed = await loop.run_once(PROJECT_ID)

    assert claimed is True
    assert jobs.calls[-1] == "nack"
    assert logger.lines == [
        LogLine("warning", "job.nack_rejected", {**_fields(job), "reason": _LOST})
    ]


async def test_a_refused_grant_skips_the_nack() -> None:
    """The grant always widens the bound (granted > attempts >= max_attempts),
    so its refusal can only mean the lease is gone. A nack without the grant
    would be the 'failed' dead end ADR-0024 rejects -- so it is not sent."""
    job = make_job(PROJECT_ID, max_attempts=1)
    jobs = _FlakyQueue([job], refuse={"grant_attempts"})
    gates = FakeHumanGateRepository()
    raised = await gates.raise_gate(
        PROJECT_ID, job.id, HumanGateRequest(kind="attempts_exhausted", prompt="more?")
    )
    await gates.answer(raised.gate_id, answer={"max_attempts": 3}, answered_by="adam")
    logger = RecordingLogger()
    loop = WorkerLoop(
        jobs=jobs,
        gates=gates,
        handler=_FixedHandler(Failure(FailureClass.WORK, "boom")),
        owner="w1",
        logger=logger,
    )

    await loop.run_once(PROJECT_ID)

    assert jobs.calls[-1] == "grant_attempts"
    assert "nack" not in jobs.calls
    assert logger.lines == [
        LogLine("warning", "job.grant_rejected", {**_fields(job), "reason": _LOST})
    ]


async def test_a_nack_refused_after_a_granted_widening_is_said() -> None:
    job = make_job(PROJECT_ID, max_attempts=1)
    jobs = _FlakyQueue([job], refuse={"nack"})
    gates = FakeHumanGateRepository()
    raised = await gates.raise_gate(
        PROJECT_ID, job.id, HumanGateRequest(kind="attempts_exhausted", prompt="more?")
    )
    await gates.answer(raised.gate_id, answer={"max_attempts": 3}, answered_by="adam")
    logger = RecordingLogger()
    loop = WorkerLoop(
        jobs=jobs,
        gates=gates,
        handler=_FixedHandler(Failure(FailureClass.WORK, "boom")),
        owner="w1",
        logger=logger,
    )

    await loop.run_once(PROJECT_ID)

    assert jobs.calls[-2:] == ["grant_attempts", "nack"]
    assert logger.lines == [
        LogLine("warning", "job.nack_rejected", {**_fields(job), "reason": _LOST})
    ]


async def test_a_park_the_queue_refused_is_said_not_raised() -> None:
    job = make_job(PROJECT_ID)
    jobs = _FlakyQueue([job], refuse={"park"})
    gates = FakeHumanGateRepository()
    logger = RecordingLogger()
    loop = WorkerLoop(
        jobs=jobs,
        gates=gates,
        handler=_FixedHandler(Park(HumanGateRequest(kind="approval", prompt="proceed?"))),
        owner="w1",
        logger=logger,
    )

    claimed = await loop.run_once(PROJECT_ID)

    assert claimed is True
    assert jobs.calls[-1] == "park"
    # The gate's notice is said first -- notifications are off by default, so nobody was
    # told -- and then the refused park.
    assert [(line.level, line.event) for line in logger.lines] == [
        ("warning", "gate.notice_undeliverable"),
        ("warning", "job.park_rejected"),
    ]
    assert logger.lines[0].fields["reason"] == "disabled"
    assert logger.lines[1] == LogLine(
        "warning", "job.park_rejected", {**_fields(job), "reason": _LOST}
    )


async def test_an_initial_lease_extension_that_raises_carries_on_at_the_default() -> None:
    """The per-kind extension is a heartbeat like any other: a failure is
    said, and the job runs on at the default lease the claim took."""
    job = make_job(PROJECT_ID)
    jobs = _FlakyQueue([job], beats=[ConnectionError("failover")])
    logger = RecordingLogger()
    loop = WorkerLoop(
        jobs=jobs,
        gates=FakeHumanGateRepository(),
        handler=_FixedHandler(Success()),
        owner="w1",
        lease=timedelta(seconds=30),
        lease_for_kind=lambda kind: timedelta(hours=2),
        logger=logger,
    )

    claimed = await loop.run_once(PROJECT_ID)

    assert claimed is True
    assert jobs.calls[:2] == ["claim", "heartbeat"]
    record = await jobs.get(job.id)
    assert record is not None
    assert record.state is JobState.SUCCEEDED
    assert logger.lines == [
        LogLine(
            "warning",
            "job.heartbeat_failed",
            {**_fields(job), "error": repr(ConnectionError("failover"))},
        )
    ]


async def test_an_initial_lease_extension_that_is_refused_is_said() -> None:
    job = make_job(PROJECT_ID)
    jobs = _FlakyQueue([job], beats=[False])
    logger = RecordingLogger()
    loop = WorkerLoop(
        jobs=jobs,
        gates=FakeHumanGateRepository(),
        handler=_FixedHandler(Success()),
        owner="w1",
        lease=timedelta(seconds=30),
        lease_for_kind=lambda kind: timedelta(hours=2),
        logger=logger,
    )

    claimed = await loop.run_once(PROJECT_ID)

    assert claimed is True
    assert logger.lines == [LogLine("warning", "job.lease_lost", {**_fields(job), "reason": _LOST})]


# -- defect triage and gate notices ---------------------------------------------------


class _Triage:
    """Records failures and answers every triage with `result` -- or the request itself."""

    def __init__(self, result: HumanGateRequest | None = None) -> None:
        self._result = result
        self.recorded: list[tuple[UUID, FailureClass, str]] = []
        self.triaged: list[str] = []

    async def record(self, job: JobRecord, failure_class: FailureClass, detail: str) -> None:
        self.recorded.append((job.id, failure_class, detail))

    async def triage(self, job: JobRecord, request: HumanGateRequest) -> HumanGateRequest:
        self.triaged.append(request.kind)
        return self._result if self._result is not None else request


_DEFECT = HumanGateRequest(kind="defect", prompt="failed alike", options=("requeue", "abandon"))


async def test_every_failure_is_recorded_for_triage() -> None:
    job = make_job(PROJECT_ID)
    triage = _Triage()
    jobs = FakeJobRepository([job])
    loop = WorkerLoop(
        jobs=jobs,
        gates=FakeHumanGateRepository(),
        handler=_FixedHandler(Failure(FailureClass.ENGINE, "boom")),
        owner="w1",
        defects=triage,
    )

    await loop.run_once(PROJECT_ID)

    assert triage.recorded == [(job.id, FailureClass.ENGINE, "boom")]
    # attempts remained and the failures were not one failure: nacked
    assert triage.triaged == ["attempts_exhausted"]
    assert jobs.calls[-1] == "nack"


async def test_a_job_that_keeps_failing_alike_parks_before_its_attempts_run_out() -> None:
    job = make_job(PROJECT_ID, max_attempts=9)
    jobs = FakeJobRepository([job])
    gates = FakeHumanGateRepository()
    loop = WorkerLoop(
        jobs=jobs,
        gates=gates,
        handler=_FixedHandler(Failure(FailureClass.WORK, "boom")),
        owner="w1",
        defects=_Triage(_DEFECT),
    )

    await loop.run_once(PROJECT_ID)

    assert [gate.kind for gate in gates.raised] == ["defect"]
    assert jobs.calls[-1] == "park"


async def test_an_exhausted_job_that_failed_alike_parks_on_a_defect_gate() -> None:
    job = make_job(PROJECT_ID, max_attempts=1)
    jobs = FakeJobRepository([job])
    gates = FakeHumanGateRepository()
    triage = _Triage(_DEFECT)
    loop = WorkerLoop(
        jobs=jobs,
        gates=gates,
        handler=_FixedHandler(Failure(FailureClass.WORK, "boom")),
        owner="w1",
        defects=triage,
    )

    await loop.run_once(PROJECT_ID)

    assert triage.triaged == ["attempts_exhausted"]
    assert [gate.kind for gate in gates.raised] == ["defect"]
    assert gates.raised[0].options == ("requeue", "abandon")
    assert jobs.calls[-1] == "park"


async def test_a_ladder_park_is_triaged_but_a_gate_the_handler_raised_is_not() -> None:
    job = make_job(PROJECT_ID)
    gates = FakeHumanGateRepository()
    triage = _Triage(_DEFECT)
    ladder = HumanGateRequest(kind="escalation_exhausted", prompt="grant more?")
    loop = WorkerLoop(
        jobs=FakeJobRepository([job]),
        gates=gates,
        handler=_FixedHandler(Park(ladder)),
        owner="w1",
        defects=triage,
    )
    await loop.run_once(PROJECT_ID)
    assert [gate.kind for gate in gates.raised] == ["defect"]

    other = make_job(PROJECT_ID)
    own = await gates.raise_gate(PROJECT_ID, other.id, ladder)
    triage = _Triage(_DEFECT)
    loop = WorkerLoop(
        jobs=FakeJobRepository([other]),
        gates=gates,
        handler=_FixedHandler(Park(ladder, gate=own)),
        owner="w1",
        defects=triage,
    )
    await loop.run_once(PROJECT_ID)
    assert triage.triaged == []


async def _requeued_defect(gates: FakeHumanGateRepository, job: JobRecord) -> None:
    raised = await gates.raise_gate(PROJECT_ID, job.id, _DEFECT)
    await gates.answer(raised.gate_id, answer={"choice": "requeue"}, answered_by="adam")


async def test_a_requeued_defect_that_fails_alike_parks_at_once_with_attempts_left() -> None:
    """The requeue buys one run: a ladder-parked job still has queue attempts, and must not
    spend them on a failure already known not to change."""
    job = make_job(PROJECT_ID, max_attempts=10, attempts=7)
    jobs = FakeJobRepository([job])
    gates = FakeHumanGateRepository()
    await _requeued_defect(gates, job)
    triage = _Triage(_DEFECT)
    loop = WorkerLoop(
        jobs=jobs,
        gates=gates,
        handler=_FixedHandler(Failure(FailureClass.WORK, "boom")),
        owner="w1",
        defects=triage,
    )

    await loop.run_once(PROJECT_ID)

    assert triage.triaged == ["attempts_exhausted"]
    assert [gate.kind for gate in gates.raised] == ["defect", "defect"]
    assert "nack" not in jobs.calls
    assert jobs.calls[-1] == "park"


async def test_a_requeued_defect_that_fails_differently_goes_on_within_its_attempts() -> None:
    job = make_job(PROJECT_ID, max_attempts=10, attempts=7)
    jobs = FakeJobRepository([job])
    gates = FakeHumanGateRepository()
    await _requeued_defect(gates, job)
    triage = _Triage()  # the failure changed: triage keeps the grant
    loop = WorkerLoop(
        jobs=jobs,
        gates=gates,
        handler=_FixedHandler(Failure(FailureClass.WORK, "a new error")),
        owner="w1",
        defects=triage,
    )

    await loop.run_once(PROJECT_ID)

    assert triage.triaged == ["attempts_exhausted"]
    assert len(gates.raised) == 1
    assert jobs.calls[-1] == "nack"


@pytest.mark.parametrize("latest", [None, "approval", "unanswered-defect"])
async def test_a_failure_with_attempts_left_unlike_the_others_is_nacked_whatever_its_latest_gate(
    latest: str | None,
) -> None:
    job = make_job(PROJECT_ID, max_attempts=10, attempts=3)
    jobs = FakeJobRepository([job])
    gates = FakeHumanGateRepository()
    if latest == "approval":
        raised = await gates.raise_gate(
            PROJECT_ID, job.id, HumanGateRequest(kind="approval", prompt="?")
        )
        await gates.answer(raised.gate_id, answer={"verdict": "accept"}, answered_by="adam")
    elif latest == "unanswered-defect":
        await gates.raise_gate(PROJECT_ID, job.id, _DEFECT)
    triage = _Triage()
    loop = WorkerLoop(
        jobs=jobs,
        gates=gates,
        handler=_FixedHandler(Failure(FailureClass.WORK, "boom")),
        owner="w1",
        defects=triage,
    )

    await loop.run_once(PROJECT_ID)

    assert triage.triaged == ["attempts_exhausted"]
    assert jobs.calls[-1] == "nack"


async def test_ordinary_waiting_does_not_overwrite_the_jobs_last_error() -> None:
    earlier = {"class": "work", "detail": "the check failed"}
    job = replace(make_job(PROJECT_ID), last_error=earlier)
    jobs = FakeJobRepository([job])
    loop = WorkerLoop(
        jobs=jobs,
        gates=FakeHumanGateRepository(),
        handler=_FixedHandler(Defer(retry_at=datetime.now(UTC), detail="waiting", waiting=True)),
        owner="w1",
    )

    await loop.run_once(PROJECT_ID)

    kept = await jobs.get(job.id)
    assert kept is not None and kept.last_error == earlier


async def test_an_injected_notice_service_announces_every_raised_gate() -> None:
    class _Notices:
        def __init__(self) -> None:
            self.delivered: list[tuple[UUID, int, Mapping[str, object] | None]] = []

        async def deliver(
            self,
            gate: HumanGateRecord,
            *,
            notice: int,
            config: Mapping[str, object] | None,
            waited_seconds: float = 0.0,
        ) -> object:
            self.delivered.append((gate.gate_id, notice, config))
            return None

    notices = _Notices()
    gates = FakeHumanGateRepository()
    loop = WorkerLoop(
        jobs=FakeJobRepository([make_job(PROJECT_ID)]),
        gates=gates,
        handler=_FixedHandler(Park(HumanGateRequest(kind="approval", prompt="?"))),
        owner="w1",
        notification_config={"notifications": {"enabled": True}},
        gate_notices=notices,  # type: ignore[arg-type]
    )

    await loop.run_once(PROJECT_ID)

    assert notices.delivered == [(gates.raised[0].gate_id, 0, {"notifications": {"enabled": True}})]


async def test_a_claimed_job_runs_inside_its_delivery_log_scope() -> None:
    scope = RecordingLogScope()
    seen: list[bool] = []

    class _Watching:
        async def handle(self, job: JobRecord) -> Queue.Outcome:
            seen.append(scope.active)
            return Success()

    jobs = FakeJobRepository([make_job(PROJECT_ID)])
    loop = WorkerLoop(
        jobs=jobs,
        gates=FakeHumanGateRepository(),
        handler=_Watching(),
        owner="w1",
        log_scope=scope,
    )

    assert await loop.run_once(PROJECT_ID) is True

    assert seen == [True]
    assert scope.active is False
    assert scope.bound_ids == [str(DeliveryCorrelation().for_project(PROJECT_ID).value)]


async def test_nothing_claimable_enters_no_scope() -> None:
    scope = RecordingLogScope()
    loop = WorkerLoop(
        jobs=FakeJobRepository([]),
        gates=FakeHumanGateRepository(),
        handler=_FixedHandler(Success()),
        owner="w1",
        log_scope=scope,
    )

    assert await loop.run_once(PROJECT_ID) is False

    assert scope.bound_ids == []


async def test_a_handler_exception_still_leaves_the_scope() -> None:
    scope = RecordingLogScope()
    job = make_job(PROJECT_ID)
    jobs = FakeJobRepository([job])
    loop = WorkerLoop(
        jobs=jobs,
        gates=FakeHumanGateRepository(),
        handler=_FixedHandler(RuntimeError("boom")),
        owner="w1",
        log_scope=scope,
    )

    assert await loop.run_once(PROJECT_ID) is True

    assert len(scope.bound_ids) == 1
    assert scope.active is False


async def test_jobs_blocked_by_one_cause_share_one_gate() -> None:
    """Five ready items raised five identical gates, each answered separately."""
    jobs_list = [make_job(PROJECT_ID) for _ in range(3)]
    jobs = FakeJobRepository(jobs_list)
    gates = FakeHumanGateRepository()
    handler = _FixedHandler(NoUsableEngine("claudeloop: not conformant"))
    loop = WorkerLoop(jobs=jobs, gates=gates, handler=handler, owner="w1")

    for _ in jobs_list:
        await loop.run_once(PROJECT_ID)

    assert len(gates.raised) == 1
    states = [(await jobs.get(job.id)).state for job in jobs_list]
    assert states.count(JobState.AWAITING_HUMAN) == 1
    assert states.count(JobState.READY) == 2


async def test_a_different_cause_raises_its_own_gate() -> None:
    jobs = FakeJobRepository([make_job(PROJECT_ID), make_job(PROJECT_ID)])
    gates = FakeHumanGateRepository()
    handler = _FixedHandler(NoUsableEngine("claudeloop: not conformant"))
    loop = WorkerLoop(jobs=jobs, gates=gates, handler=handler, owner="w1")

    await loop.run_once(PROJECT_ID)
    handler._outcome = NoUsableEngine("claudeloop: login failed")
    await loop.run_once(PROJECT_ID)

    assert len(gates.raised) == 2


async def test_loops_that_block_at_once_still_raise_one_gate() -> None:
    jobs = FakeJobRepository([make_job(PROJECT_ID) for _ in range(3)])
    gates = FakeHumanGateRepository()
    lock = asyncio.Lock()
    loops = [
        WorkerLoop(
            jobs=jobs,
            gates=gates,
            handler=_FixedHandler(NoUsableEngine("claudeloop: not conformant")),
            owner=f"w{n}",
            gate_lock=lock,
        )
        for n in range(3)
    ]

    await asyncio.gather(*(loop.run_once(PROJECT_ID) for loop in loops))

    assert len(gates.raised) == 1


async def test_a_replayed_job_parks_on_the_gate_it_already_raised() -> None:
    """A worker that died between raising the gate and parking leaves both: no second gate."""
    job = make_job(PROJECT_ID)
    jobs = FakeJobRepository([job])
    gates = FakeHumanGateRepository()
    await gates.raise_gate(
        PROJECT_ID, job.id, HumanGateRequest(kind="no_usable_engine", prompt="said before")
    )
    handler = _FixedHandler(NoUsableEngine("claudeloop: not conformant"))

    await WorkerLoop(jobs=jobs, gates=gates, handler=handler, owner="w1").run_once(PROJECT_ID)

    assert len(gates.raised) == 1
    assert (await jobs.get(job.id)).state is JobState.AWAITING_HUMAN
