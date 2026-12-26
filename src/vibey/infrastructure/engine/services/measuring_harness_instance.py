# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Measure every answer the test harness gives (sub-doctrine 8.g, issue #651).

It wraps the one seam every backend feeds, `HarnessInstanceInterface.handle`, and returns what
the inner instance returned. A measurement that cannot be recorded raises: it is not hidden.
"""

from collections.abc import Callable, Mapping
from datetime import datetime
from typing import ClassVar, cast
from uuid import UUID, uuid4

from vibey.application.engine.services.interfaces.clock_interface import ClockInterface
from vibey.application.engine.services.interfaces.measurement_port_interface import (
    MeasurementPortInterface,
)
from vibey.domain.engine.contracts.test_run_request import TestRunRequest
from vibey.domain.engine.models.answer_status import AnswerStatus
from vibey.domain.engine.models.measured_outcome import MeasuredOutcome
from vibey.domain.engine.models.measured_subject import MeasuredSubject
from vibey.domain.engine.models.measurement import Measurement
from vibey.domain.engine.models.metric import Metric
from vibey.domain.engine.models.reading import Reading
from vibey.domain.engine.models.subject_kind import SubjectKind
from vibey.domain.engine.models.test_outcome import TestOutcome
from vibey.domain.engine.models.test_run_result import TestRunResult
from vibey.infrastructure.engine.services.interfaces.harness_instance_interface import (
    HarnessInstanceInterface,
)
from vibey.infrastructure.engine.services.interfaces.measuring_harness_instance_interface import (
    MeasuringHarnessInstanceInterface,
)
from vibey.infrastructure.engine.services.interfaces.test_harness_run_store_interface import (
    TestHarnessRunStoreInterface,
)


class MeasuringHarnessInstance(HarnessInstanceInterface, MeasuringHarnessInstanceInterface):
    _UNRUN: ClassVar[Mapping[AnswerStatus, tuple[MeasuredOutcome, str]]] = {
        AnswerStatus.SATURATED: (MeasuredOutcome.REJECTED, "saturated"),
        AnswerStatus.PARKED: (MeasuredOutcome.REJECTED, "parked"),
        AnswerStatus.STILL_RUNNING: (MeasuredOutcome.SAMPLED, "still running"),
    }
    _RAN: ClassVar[Mapping[TestOutcome, MeasuredOutcome]] = {
        TestOutcome.PASSED: MeasuredOutcome.OK,
        TestOutcome.FAILED: MeasuredOutcome.FAILED,
        TestOutcome.CRASHED: MeasuredOutcome.FAILED,
        TestOutcome.TIMED_OUT: MeasuredOutcome.TIMED_OUT,
        TestOutcome.UNEXECUTABLE: MeasuredOutcome.REJECTED,
        TestOutcome.ABANDONED: MeasuredOutcome.CANCELLED,
    }

    def __init__(
        self,
        inner: HarnessInstanceInterface,
        *,
        store: TestHarnessRunStoreInterface,
        measurements: MeasurementPortInterface,
        clock: ClockInterface,
        ids: Callable[[], UUID] = uuid4,
    ) -> None:
        self._inner = inner
        self._store = store
        self._measurements = measurements
        self._clock = clock
        self._ids = ids

    async def abandon_current(self) -> None:
        await self._inner.abandon_current()

    async def handle(self, request: TestRunRequest, *, delivery_count: int = 0) -> TestRunResult:
        started = self._clock.now()
        try:
            result: TestRunResult = await self._inner.handle(request, delivery_count=delivery_count)
        except Exception as exc:
            await self._record(
                request,
                started,
                self._clock.now(),
                MeasuredOutcome.FAILED,
                f"{type(exc).__name__}: {exc}",
            )
            raise
        ended = self._clock.now()
        outcome, detail = self._judge(result)
        await self._record(request, started, ended, outcome, detail, result)
        return result

    def _judge(self, result: TestRunResult) -> tuple[MeasuredOutcome, str]:
        unrun = self._UNRUN.get(result.status)
        if unrun is not None:
            return unrun
        # An executed or reused answer always carries an outcome: TestRunResult refuses
        # to be built without one, so this only tells the type checker.
        outcome = cast(TestOutcome, result.outcome)
        return self._RAN[outcome], f"{result.status.value}:{outcome.value}"

    def _load(self, result: TestRunResult) -> tuple[Reading, ...]:
        if result.status is not AnswerStatus.EXECUTED or result.key is None:
            return ()
        for record in self._store.attempts(result.key):
            if record.run_id == result.run_id and record.load_after is not None:
                return (Reading(Metric.CPU_LOAD_1M, record.load_after.load1),)
        return ()

    async def _record(
        self,
        request: TestRunRequest,
        started: datetime,
        ended: datetime,
        outcome: MeasuredOutcome,
        detail: str,
        result: TestRunResult | None = None,
    ) -> None:
        waited = max(0.0, (started - request.requested_at).total_seconds())
        command = " ".join(request.selection.command)
        # A subject name is short and printable; an odd command must not cost the answer.
        name = "".join(c if c >= " " else " " for c in command)[: MeasuredSubject.MAX_NAME_CHARS]
        readings = (
            Reading(Metric.LATENCY_SECONDS, (ended - started).total_seconds()),
            Reading(Metric.WAIT_SECONDS, waited),
        )
        await self._measurements.record(
            Measurement(
                measurement_id=self._ids(),
                subject=MeasuredSubject(SubjectKind.TEST_RUN, name if name.strip() else "test run"),
                outcome=outcome,
                started_at=started,
                ended_at=ended,
                readings=readings if result is None else readings + self._load(result),
                instance="" if result is None else result.backend,
                detail=detail[: Measurement.MAX_DETAIL_CHARS],
                causation_id=None if result is None else result.run_id,
            )
        )
