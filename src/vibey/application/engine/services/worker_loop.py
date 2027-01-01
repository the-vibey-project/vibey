# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import asyncio
import contextlib
from collections.abc import Callable, Mapping
from contextlib import AbstractAsyncContextManager
from datetime import UTC, datetime, timedelta
from typing import cast
from uuid import UUID

from vibey.application.engine.contracts.human_gate_record import HumanGateRecord
from vibey.application.engine.contracts.human_gate_request import HumanGateRequest
from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.models.capacity_deferred import CapacityDeferred
from vibey.application.engine.models.defer import Defer
from vibey.application.engine.models.engine_queue_saturated import EngineQueueSaturated
from vibey.application.engine.models.failure import Failure
from vibey.application.engine.models.model_reply_unreadable import ModelReplyUnreadable
from vibey.application.engine.models.no_usable_engine import NoUsableEngine
from vibey.application.engine.models.park import Park
from vibey.application.engine.models.queue import Queue
from vibey.application.engine.models.success import Success
from vibey.application.engine.models.worker import Worker
from vibey.application.engine.services.gate_notice_service import GateNoticeService
from vibey.application.engine.services.interfaces.defect_triage_interface import (
    DefectTriageInterface,
)
from vibey.application.engine.services.interfaces.eternity_gate_interface import (
    EternityGateInterface,
)
from vibey.application.engine.services.interfaces.eternity_recorder_interface import (
    EternityRecorderInterface,
)
from vibey.application.engine.services.interfaces.gate_notice_service_interface import (
    GateNoticeServiceInterface,
)
from vibey.application.engine.services.interfaces.human_gate_repository_interface import (
    HumanGateRepositoryInterface,
)
from vibey.application.engine.services.interfaces.job_handler_interface import JobHandlerInterface
from vibey.application.engine.services.interfaces.job_repository_interface import (
    JobRepositoryInterface,
)
from vibey.application.engine.services.interfaces.job_scope_interface import JobScopeInterface
from vibey.application.engine.services.interfaces.log_correlation_scope_interface import (
    LogCorrelationScopeInterface,
)
from vibey.application.engine.services.interfaces.logger_interface import LoggerInterface
from vibey.application.engine.services.interfaces.notification_sink_interface import (
    NotificationSinkInterface,
)
from vibey.application.engine.services.interfaces.sabbath_gate_interface import SabbathGateInterface
from vibey.application.engine.services.interfaces.telemetry_metrics_interface import (
    TelemetryMetricsInterface,
)
from vibey.application.engine.services.interfaces.telemetry_span_interface import (
    TelemetrySpanInterface,
)
from vibey.application.engine.services.interfaces.telemetry_tracer_interface import (
    TelemetryTracerInterface,
)
from vibey.application.engine.services.interfaces.wake_lock_interface import WakeLockInterface
from vibey.application.engine.services.interfaces.worker_loop_interface import WorkerLoopInterface
from vibey.application.engine.services.job_scope import JobScope
from vibey.application.engine.services.standard_library_logger import StandardLibraryLogger
from vibey.domain.engine.models.classified_failure import ClassifiedFailure
from vibey.domain.engine.models.failure_class import FailureClass
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.services.defect import Defect
from vibey.domain.engine.services.delivery_correlation import DeliveryCorrelation
from vibey.domain.engine.services.gate_notice import GateNotice
from vibey.domain.engine.services.interfaces.delivery_correlation_interface import (
    DeliveryCorrelationInterface,
)
from vibey.domain.engine.services.job import Job


class WorkerLoop(WorkerLoopInterface):
    def __init__(
        self,
        *,
        jobs: JobRepositoryInterface,
        gates: HumanGateRepositoryInterface,
        handler: JobHandlerInterface,
        owner: str,
        lease: timedelta = timedelta(seconds=30),
        lease_for_kind: Callable[[str], timedelta] | None = None,
        attempts_grant_step: int = 3,
        logger: LoggerInterface | None = None,
        notifications: NotificationSinkInterface | None = None,
        notification_config: Mapping[str, object] | None = None,
        tracer: TelemetryTracerInterface | None = None,
        metrics: TelemetryMetricsInterface | None = None,
        telemetry_enabled: bool = True,
        scope: JobScopeInterface | None = None,
        sabbath: SabbathGateInterface | None = None,
        eternity: EternityGateInterface | None = None,
        eternity_recorder: EternityRecorderInterface | None = None,
        gate_notices: GateNoticeServiceInterface | None = None,
        defects: DefectTriageInterface | None = None,
        log_scope: LogCorrelationScopeInterface | None = None,
        correlation: DeliveryCorrelationInterface | None = None,
        gate_lock: asyncio.Lock | None = None,
        shared_gate_wait: timedelta = timedelta(minutes=1),
        wake_lock: WakeLockInterface | None = None,
    ) -> None:
        self._wake_lock = wake_lock
        # Sub-doctrine 8.i: from sundown Friday to sundown Saturday this worker claims
        # nothing. Jobs wait exactly where the queue put them -- paused, not failed (10.f)
        # -- and the first poll after the window claims again. None keeps no Sabbath, which
        # only a caller with no host to read (a test harness) may choose.
        self._sabbath = sabbath
        self._resting_until: datetime | None = None
        # #1178: ETERNITY's one lane and its rest. None runs flat out, as before.
        self._eternity = eternity
        self._eternity_recorder = eternity_recorder
        self._held_for: str | None = None
        self._jobs = jobs
        # Binds the running job around the handler call alone.
        self._scope = scope if scope is not None else JobScope.production()
        self._gates = gates
        self._handler = handler
        self._owner = owner
        self._lease = lease
        self._lease_for_kind = lease_for_kind
        # How many further attempts the exhaustion park suggests. A number
        # a project may well want to tune, so it is a key rather than a
        # literal (ADR-0018); the default matches the one build.implement's
        # `escalation_exhausted` prompt has always printed.
        self._attempts_grant_step = attempts_grant_step
        self._notifications = notifications
        self._notification_config = notification_config
        self._tracer = tracer if telemetry_enabled else None
        self._metrics = metrics if telemetry_enabled else None
        self._log: LoggerInterface = (
            logger if logger is not None else StandardLibraryLogger(__name__, owner=owner)
        )
        # Without a store the notices are still sent and said, just not recorded: what a
        # harness composes. The composition root always hands in the recording service.
        self._gate_notices: GateNoticeServiceInterface = (
            gate_notices
            if gate_notices is not None
            else GateNoticeService(sink=notifications, store=None, logger=self._log)
        )
        # None: every exhaustion offers its grant, as before defects were told apart.
        self._defects = defects
        # None: log lines carry no correlation id, which only a harness chooses.
        self._log_scope = log_scope
        self._correlation = correlation if correlation is not None else DeliveryCorrelation()
        # Shared by a worker's drive loops, so only one of them raises a cause's gate.
        self._gate_lock = gate_lock if gate_lock is not None else asyncio.Lock()
        self._shared_gate_wait = shared_gate_wait

    def _resting(self) -> bool:
        """Whether 8.i holds now. Logs the rest once when it begins and once when it ends,
        not on every poll, so a rested worker is visible without flooding the log."""
        held = self._sabbath.hold() if self._sabbath is not None else None
        if held is not None:
            if self._resting_until != held.resumes:
                self._resting_until = held.resumes
                self._log.info(
                    "sabbath.resting",
                    owner=self._owner,
                    resumes=held.resumes.isoformat(),
                    basis=held.basis,
                )
            return True
        if self._resting_until is not None:
            self._log.info(
                "sabbath.ended", owner=self._owner, rested_until=self._resting_until.isoformat()
            )
            self._resting_until = None
        return False

    async def run_once(self, project_id: UUID) -> bool:
        """Claims and executes at most one job. Returns False if there was
        nothing claimable."""
        if self._resting() or await self._holding(project_id):
            return False
        job = None
        try:
            job = await self._jobs.claim(project_id, owner=self._owner, lease=self._lease)
            if job is not None:
                await self._run_correlated(project_id, job)
        finally:
            if self._eternity is not None:
                self._eternity.release(worked=job is not None)
        return job is not None

    async def _holding(self, project_id: UUID) -> bool:
        """Whether ETERNITY holds the lane back now. Says so once per cause, not per poll.

        The gate answers "host" only when it has just decided to back off (the polls after
        it say "rest"), so each such answer is one decision for the ledger."""
        hold = self._eternity.admit() if self._eternity is not None else None
        cause = None if hold is None else hold.cause
        if hold is not None and cause != self._held_for:
            self._log.info("eternity.holding", owner=self._owner, cause=cause, detail=hold.detail)
        self._held_for = cause
        if hold is not None and hold.cause == "host" and self._eternity_recorder is not None:
            await self._eternity_recorder.backed_off(project_id, hold, owner=self._owner)
        return hold is not None

    async def _run_correlated(self, project_id: UUID, job: JobRecord) -> None:
        # Everything the job says, through its settle and the notices it raises,
        # carries its delivery's id (7.c). The claim and the idle poll carry none.
        with (
            contextlib.nullcontext()
            if self._log_scope is None
            else self._log_scope.bound(self._correlation.for_project(project_id))
        ):
            await self._run_claimed(job)

    async def _run_claimed(self, job: JobRecord) -> None:
        claimed_at = datetime.now(UTC)
        self._record_queue_latency(job, claimed_at)

        # Lease duration is per-kind (a build.implement run takes hours; a
        # triage takes minutes). The kind isn't known until after the claim,
        # so claim at the short default and immediately extend once resolved.
        # An extension that fails or is refused is said by `_beat` and the job
        # carries on at the default, which the heartbeat loop keeps alive (or
        # reports lost) at that lease's own cadence -- it is not a reason to
        # drop a job this worker has already claimed (#211).
        lease = self._lease
        if self._lease_for_kind is not None:
            resolved = self._lease_for_kind(job.kind)
            if resolved != self._lease and await self._beat(job, lease=resolved):
                lease = resolved

        started_at = datetime.now(UTC)
        with self._job_span(job) as span:
            heartbeat_task = asyncio.ensure_future(self._heartbeat_forever(job, lease=lease))
            try:
                try:
                    async with self._awake():
                        with self._scope.bound(job):
                            outcome = await self._handler.handle(job)
                except asyncio.CancelledError:
                    # Stopped, not failed: hand the job back now instead of leaving it
                    # leased until the lease expires.
                    await self._release(job)
                    raise
                except CapacityDeferred as exc:
                    outcome = Defer(
                        exc.retry_at,
                        exc.detail,
                        capacity=True,
                        capacity_state=exc.capacity_state,
                    )
                except NoUsableEngine as exc:
                    outcome = await self._blocked_on_engines(job, exc.detail)
                except ModelReplyUnreadable as exc:
                    outcome = Park(
                        HumanGateRequest(
                            kind=Job.UNREADABLE_REPLY_GATE_KIND,
                            prompt=(
                                f"{exc}. No further session is bought until you answer: "
                                f"--choice {Defect.DEFECT_REQUEUE} to ask again, or "
                                f"--choice {Defect.DEFECT_ABANDON} to cancel this job."
                            ),
                            options=Defect.DEFECT_OPTIONS,
                        ),
                        error={"class": FailureClass.ENGINE.value, "detail": str(exc)},
                    )
                except EngineQueueSaturated as exc:
                    # Busy is not a capacity signal (ADR-0046 §5): no circuit, no attempt.
                    outcome = Defer(exc.retry_at, exc.detail, capacity=False)
                except ClassifiedFailure as exc:
                    # A failure that knows its cause is recorded as that cause: an
                    # exhausted model output budget is CAPACITY and a malformed model
                    # answer is ENGINE, and the exhausted-attempts gate says which.
                    outcome = Failure(exc.failure_class, str(exc))
                except Exception as exc:  # noqa: BLE001 - any handler bug becomes a VIBEY-class nack
                    outcome = Failure(FailureClass.VIBEY, str(exc))
            finally:
                heartbeat_task.cancel()
                with contextlib.suppress(asyncio.CancelledError):
                    await heartbeat_task
            if span is not None:
                span.set_attribute("outcome", type(outcome).__name__)

        self._record_phase_duration(job, started_at)

        await self._settle(job, outcome)

    def _awake(self) -> AbstractAsyncContextManager[None]:
        return contextlib.nullcontext() if self._wake_lock is None else self._wake_lock.held()

    async def _blocked_on_engines(self, job: JobRecord, detail: str) -> Park | Defer:
        """One gate per cause: every job an engine fault blocks used to raise its own.

        The first raises the gate and parks; the others wait, unparked, and run once a
        person has answered it and fixed the cause."""
        request = HumanGateRequest(
            kind=Job.NO_USABLE_ENGINE_GATE_KIND,
            prompt=(
                f"No engine can take this job, and waiting will not change that. {detail}. "
                "Fix the cause (an engine's own login, or `vibey doctor --conformance "
                "--record`), then answer anything to retry."
            ),
        )
        async with self._gate_lock:
            for gate in await self._gates.open_for_project(job.project_id):
                if gate.job_id != job.id and (gate.kind, gate.prompt) == (
                    request.kind,
                    request.prompt,
                ):
                    return Defer(
                        datetime.now(UTC) + self._shared_gate_wait,
                        f"waiting on gate {gate.gate_id}: {detail}",
                        waiting=True,
                    )
            existing = await self._gates.latest_for_job(job.id, include_queue_gates=True)
            if existing is not None and existing.answer is None:
                return Park(request)
            raised = await self._gates.raise_gate(job.project_id, job.id, request)
        return Park(request, gate=raised)

    async def _release(self, job: JobRecord) -> None:
        """Releases a cancelled job's lease without consuming an attempt. A database that
        cannot be reached leaves the lease to expire, as before."""
        with contextlib.suppress(Exception):
            released = await self._jobs.defer(
                job.id,
                owner=self._owner,
                retry_at=datetime.now(UTC),
                error={"class": FailureClass.VIBEY.value, "detail": "the worker was stopped"},
            )
            self._landed(released, event="job.release_rejected", job=job)

    async def _settle(self, job: JobRecord, outcome: Queue.Outcome) -> None:
        if isinstance(outcome, Success):
            acked = await self._jobs.ack(job.id, owner=self._owner)
            self._landed(acked, event="job.ack_rejected", job=job)
        elif isinstance(outcome, Failure):
            await self._settle_failure(job, outcome)
        elif isinstance(outcome, Park):
            # A gate the handler raised itself is announced as it stands; one it asks
            # for is triaged first, so an exhausted ladder is not offered as a grant
            # when its failures were all one failure.
            request = (
                outcome.request
                if outcome.gate is not None
                else await self._triaged(job, outcome.request)
            )
            await self._raise_and_park(job, request, created_gate=outcome.gate, error=outcome.error)
        elif isinstance(outcome, Defer):
            # A defer used to leave no trace outside `job.last_error`: the
            # queue showed 0 failed, 0 parked and a job quietly sliding its
            # run_after, so a BUILD that could never select an engine was
            # indistinguishable from an idle worker, and the only way to see
            # why was a hand-written SQL query. Say it out loud instead.
            #
            # The line is emitted AFTER the transition, never before. `defer`
            # returns False when this worker no longer holds the lease -- it
            # expired mid-handler and another worker claimed the row -- and it
            # can fail before committing. Announcing first would assert a
            # `retry_at` that never moved, and a reader chasing that line finds
            # a job whose run_after disagrees with the log: a false record is
            # worse than the silence this block exists to end.
            deferred = await self._jobs.defer(
                job.id,
                owner=self._owner,
                retry_at=outcome.retry_at,
                error={"class": FailureClass.CAPACITY.value, "detail": outcome.detail},
                keep_last_error=outcome.waiting,
            )
            if not self._landed(deferred, event="job.defer_rejected", job=job):
                return
            # Capacity is the one that warrants a warning. Routine
            # verify-repair waits are Defers too (see `Defer.capacity`), and
            # crying wolf on every one of those is how a warning stops being
            # read at all.
            say = self._log.warning if outcome.capacity else self._log.info
            say(
                "job.deferred",
                **self._job_fields(job),
                work_item=job.work_item_id,
                capacity=outcome.capacity,
                reason=outcome.detail,
                retry_at=outcome.retry_at.isoformat(),
            )

    async def _settle_failure(self, job: JobRecord, outcome: Failure) -> None:
        """Nack while attempts remain; park with a grant once they are gone.

        `nack`'s SQL turns the last attempt into ``state='failed'``, which is
        the dead end ADR-0024 rejects by name: the work item stops, no
        human_gate row explains why, and nobody is asked. So the bound is
        read here first. An answered grant widens it durably (the row, not
        just this process) before the nack, because the repository decides
        'failed' from the row's own `max_attempts` and would otherwise kill
        a job the human had just paid for.
        """
        error = {"class": outcome.failure_class.value, "detail": outcome.detail}
        # Every failure is recorded before anything else, so the history a later
        # exhaustion reads includes this one whichever way this settle ends.
        if self._defects is not None:
            await self._defects.record(job, outcome.failure_class, outcome.detail)
        if job.attempts < job.max_attempts:
            if await self._parked_as_defect(job, outcome):
                return
            nacked = await self._jobs.nack(job.id, owner=self._owner, error=error)
            self._landed(nacked, event="job.nack_rejected", job=job)
            return

        gate = await self._gates.latest_for_job(job.id, include_queue_gates=True)
        granted = self._granted_attempts(gate)
        if granted is not None and granted > job.attempts:
            # `granted > attempts >= max_attempts`, and only a lease-guarded
            # write ever changes the row's bound, so the grant always widens
            # it: a refusal here can only mean the lease is gone. The nack is
            # then skipped, not merely logged -- a nack without the grant is
            # the 'failed' dead end this branch exists to avoid, and it would
            # be refused by the same lease guard anyway.
            widened = await self._jobs.grant_attempts(
                job.id, owner=self._owner, max_attempts=granted
            )
            if not self._landed(widened, event="job.grant_rejected", job=job):
                return
            nacked = await self._jobs.nack(job.id, owner=self._owner, error=error)
            self._landed(nacked, event="job.nack_rejected", job=job)
            return

        await self._raise_and_park(
            job, await self._triaged(job, self._exhausted_request(job, outcome))
        )

    def _exhausted_request(self, job: JobRecord, outcome: Failure) -> HumanGateRequest:
        limit = job.max_attempts
        return HumanGateRequest(
            kind=Worker.EXHAUSTED_GATE_KIND,
            prompt=(
                f"job {job.kind!r} exhausted its {limit} attempts on the last "
                f"failure ({outcome.failure_class.value}: {outcome.detail}). Grant "
                f"more by answering --raw "
                f"'{{\"{Worker.ATTEMPTS_GRANT_KEY}\": {limit + self._attempts_grant_step}}}', "
                "or fix the item by hand and answer anything to retry it once."
            ),
        )

    async def _parked_as_defect(self, job: JobRecord, outcome: Failure) -> bool:
        """Parks a job whose recent failures were all one failure, attempts left or not.

        Waiting for the attempts to run out only paid for more of the same failure. It
        also holds a requeued defect to one run: a ladder-parked job still has queue
        attempts, and must not spend them on a failure already known not to change. A
        different failure means something moved, and the job goes on."""
        if self._defects is None:
            return False
        request = await self._defects.triage(job, self._exhausted_request(job, outcome))
        if request.kind != Job.DEFECT_GATE_KIND:
            return False
        await self._raise_and_park(job, request)
        return True

    async def _triaged(self, job: JobRecord, request: HumanGateRequest) -> HumanGateRequest:
        """`request`, or the `defect` gate that replaces a grant when the job's recent
        failures were all one failure."""
        if self._defects is None:
            return request
        return await self._defects.triage(job, request)

    def _granted_attempts(self, gate: HumanGateRecord | None) -> int | None:
        """The attempt bound a human granted on this job's latest gate, if
        any. A gate of another kind, or one answered without the grant key,
        simply grants nothing."""
        if gate is None or gate.answer is None:
            return None
        # Imported inside the method, not at module scope: build_verify_handler
        # imports this module's outcome vocabulary, so a top-level import would
        # close an import cycle. Reusing the family's one parser still beats a
        # second copy of it (ADR-0017) -- see the follow-up to give the grant
        # parsers a shared home so this can become an ordinary import.
        from vibey.application.engine.services.build_verify_handler import BuildVerifyHandler

        return BuildVerifyHandler.granted_limit(gate.answer, Worker.ATTEMPTS_GRANT_KEY)

    async def _raise_and_park(
        self,
        job: JobRecord,
        request: HumanGateRequest,
        *,
        created_gate: HumanGateRecord | None = None,
        error: Mapping[str, object] | None = None,
    ) -> None:
        # The gate is raised before the lease is released, so there is
        # never a window where the job looks claimable again before the
        # human_gate row exists to explain why it is parked.
        #
        # Some handlers raise their gate themselves before returning Park. They
        # return that record in the outcome so this seam can notify the newly
        # created gate exactly once; an already-open gate from an earlier run is
        # deliberately not notified again.
        gate = created_gate
        if gate is None:
            existing = await self._gates.latest_for_job(job.id, include_queue_gates=True)
            if existing is None or existing.answer is not None:
                gate = await self._gates.raise_gate(job.project_id, job.id, request)
        if gate is not None:
            await self._gate_notices.deliver(
                gate, notice=GateNotice.RAISED_NOTICE, config=self._notification_config
            )
        parked = await self._jobs.park(job.id, owner=self._owner, error=error)
        self._landed(parked, event="job.park_rejected", job=job)

    def _record_queue_latency(self, job: JobRecord, claimed_at: datetime) -> None:
        if self._metrics is None:
            return
        phase = job.phase if isinstance(job.phase, Phase) else job.phase.value
        with contextlib.suppress(Exception):
            self._metrics.record_queue_latency(
                job.project_id,
                phase,
                job.kind,
                max((claimed_at - job.created_at).total_seconds(), 0.0),
            )

    def _record_phase_duration(self, job: JobRecord, started_at: datetime) -> None:
        if self._metrics is None:
            return
        phase = job.phase if isinstance(job.phase, Phase) else job.phase.value
        with contextlib.suppress(Exception):
            self._metrics.record_phase_duration(
                job.project_id,
                job.cycle,
                phase,
                max((datetime.now(UTC) - started_at).total_seconds(), 0.0),
            )

    def _job_span(
        self, job: JobRecord
    ) -> contextlib.AbstractContextManager[TelemetrySpanInterface | None]:
        if self._tracer is None:
            return contextlib.nullcontext(None)
        phase = job.phase if isinstance(job.phase, Phase) else job.phase.value
        return cast(
            contextlib.AbstractContextManager[TelemetrySpanInterface | None],
            self._tracer.trace_job(
                project_id=job.project_id,
                cycle=job.cycle,
                phase=phase,
                job_kind=job.kind,
            ),
        )

    async def _heartbeat_forever(self, job: JobRecord, *, lease: timedelta) -> None:
        """Keeps the lease alive while the handler runs.

        Nothing this loop meets may escape it. `run_once` awaits the task in
        its `finally`, so an exception stored here used to re-raise there:
        `_settle` was never reached, a finished -- and paid-for -- session was
        never acked, and the exception took the worker process down, with
        every parallel drive loop in it (#211). A beat that fails is a
        transient, said by `_beat` and retried at the next interval; beating
        at a third of the lease leaves room to miss one. A beat the queue
        *refuses* is different: the lease is gone and the row may already be
        another worker's, so there is nothing left to keep alive -- stop.
        """
        interval = lease.total_seconds() / 3
        try:
            while True:
                await asyncio.sleep(interval)
                if await self._beat(job, lease=lease) is False:
                    return
        except asyncio.CancelledError:
            pass

    async def _beat(self, job: JobRecord, *, lease: timedelta) -> bool | None:
        """One lease extension, which never raises.

        True: extended. False: refused -- this worker no longer holds the
        lease (said at warning as `job.lease_lost`). None: the call itself
        failed (a pool timeout, a failover), so whether the lease is still
        held is unknown; said at warning as `job.heartbeat_failed`, and the
        next beat finds out.
        """
        try:
            held = await self._jobs.heartbeat(job.id, owner=self._owner, lease=lease)
        except Exception as exc:  # noqa: BLE001 - a transient fault must not reach the settle path
            self._log.warning("job.heartbeat_failed", **self._job_fields(job), error=repr(exc))
            return None
        return self._landed(held, event="job.lease_lost", job=job)

    def _landed(self, applied: bool, *, event: str, job: JobRecord) -> bool:
        """Says so when a lease-guarded queue write did not land, and hands
        the answer back so the caller can stop.

        Every write this loop makes to a claimed job -- heartbeat, ack, nack,
        grant, park, defer -- is guarded on the lease and reports whether it
        took. False means the lease expired mid-handler and the row has been
        reaped or claimed by another worker: the transition did not happen,
        and on a settle the work this worker just did is discarded. That is
        said at warning, never raised: raising would kill the worker process,
        and every parallel drive loop in it, over a job that is no longer this
        worker's to settle.
        """
        if not applied:
            self._log.warning(
                event, **self._job_fields(job), reason="lease no longer held by this worker"
            )
        return applied

    @staticmethod
    def _job_fields(job: JobRecord) -> dict[str, str]:
        """The coordinates every line about a job carries."""
        return {
            "job_id": str(job.id),
            "project_id": str(job.project_id),
            "phase": job.phase.value,
            "kind": job.kind,
        }
