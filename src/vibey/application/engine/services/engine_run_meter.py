# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Measures one engine run from the events it emits (8.g)."""

from __future__ import annotations

import math
from collections.abc import Callable
from datetime import datetime
from uuid import UUID, uuid4

from vibey.application.engine.contracts.engine_event import EngineEvent
from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.services.interfaces.engine_run_meter_interface import (
    EngineRunMeterInterface,
)
from vibey.application.engine.services.interfaces.run_outcome_interface import RunOutcomeInterface
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.measured_outcome import MeasuredOutcome
from vibey.domain.engine.models.measured_subject import MeasuredSubject
from vibey.domain.engine.models.measurement import Measurement
from vibey.domain.engine.models.measurement_scope import MeasurementScope
from vibey.domain.engine.models.metric import Metric
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.reading import Reading
from vibey.domain.engine.models.subject_kind import SubjectKind
from vibey.domain.engine.services.engine import Engine


class EngineRunMeter(EngineRunMeterInterface):
    """Totals one run's turns, tokens and spend from its `TurnCompleted` events.

    Only the flat keys `input_tokens`, `output_tokens`, `cost_usd` and `model` are read.
    claudeloop emits all four; qwenloop (and so gptossloop) emits no model or cost, and
    codexloop nests its token counts under `usage`, so those read as zero here.
    """

    def __init__(self, *, engine_id: EngineId, started_at: datetime) -> None:
        self._engine_id = engine_id
        self._started_at = started_at
        self._turns = 0
        self._input_tokens = 0.0
        self._output_tokens = 0.0
        self._cost_usd: float | None = None
        self._model = ""

    def observe(self, event: EngineEvent) -> None:
        if event.kind != EventKind.TURN_COMPLETED.value:
            return
        self._turns += 1
        self._input_tokens += self._count(event.payload.get("input_tokens")) or 0.0
        self._output_tokens += self._count(event.payload.get("output_tokens")) or 0.0
        cost = self._count(event.payload.get("cost_usd"))
        if cost is not None:
            self._cost_usd = (self._cost_usd or 0.0) + cost
        model = event.payload.get("model")
        # A name a `MeasuredSubject` would refuse is not kept: a finished run never fails on it.
        if (
            isinstance(model, str)
            and model.strip()
            and len(model) <= MeasuredSubject.MAX_NAME_CHARS
            and all(c >= " " for c in model)
        ):
            self._model = model

    def measurements(
        self,
        *,
        outcome: RunOutcomeInterface,
        job: JobRecord,
        run_id: UUID,
        ended_at: datetime,
        ids: Callable[[], UUID] = uuid4,
    ) -> tuple[Measurement, ...]:
        if not isinstance(job.phase, Phase):
            raise ValueError(
                f"job {job.id} is in phase {job.phase}, which this vibey does not know; "
                "it will not measure into it"
            )
        scope = MeasurementScope(job.project_id, job.cycle, job.phase, job.id)
        # A wall clock can step back; that costs the latency, never the finished run.
        ended_at = max(ended_at, self._started_at)
        latency = (ended_at - self._started_at).total_seconds()
        result, detail = self._ladder(outcome)
        totals = [
            Reading(Metric.TURNS, self._turns),
            Reading(Metric.INPUT_TOKENS, self._input_tokens),
            Reading(Metric.OUTPUT_TOKENS, self._output_tokens),
        ]
        if latency > 0 and self._output_tokens > 0:
            totals.append(Reading(Metric.TOKENS_PER_SECOND, self._output_tokens / latency))
        own = [Reading(Metric.LATENCY_SECONDS, latency)]
        if self._cost_usd is not None:
            own.append(Reading(Metric.COST_USD, self._cost_usd))
        subjects = [
            (MeasuredSubject(SubjectKind.LOOP, self._engine_id.value), (*own, *totals), detail)
        ]
        if self._model:
            subjects.append(
                (
                    MeasuredSubject(SubjectKind.MODEL, self._model),
                    tuple(totals),
                    f"via {self._engine_id.value}",
                )
            )
        return tuple(
            Measurement(
                measurement_id=ids(),
                subject=subject,
                outcome=result,
                started_at=self._started_at,
                ended_at=ended_at,
                readings=readings,
                detail=said,
                causation_id=run_id,
                scope=scope,
            )
            for subject, readings, said in subjects
        )

    @staticmethod
    def _count(value: object) -> float | None:
        if isinstance(value, bool) or not isinstance(value, int | float):
            return None
        return float(value) if math.isfinite(value) and value >= 0 else None

    @staticmethod
    def _ladder(outcome: RunOutcomeInterface) -> tuple[MeasuredOutcome, str]:
        """First match wins: a capacity rejection outranks everything, a deadline a claim."""
        if outcome.capacity_rejected:
            said = outcome.capacity_state or "capacity rejected"
            return MeasuredOutcome.REJECTED, said[: Measurement.MAX_DETAIL_CHARS]
        if outcome.timed_out_after is not None:
            minutes = outcome.timed_out_after.total_seconds() / 60
            return MeasuredOutcome.TIMED_OUT, f"stopped after {minutes:g} minutes"
        if outcome.complete:
            return MeasuredOutcome.OK, ""
        if outcome.exit_code == Engine.EXIT_CODE_WIND_DOWN:
            return MeasuredOutcome.CANCELLED, "wind-down (exit 75)"
        said = "incomplete" if outcome.exit_code is None else f"exit {outcome.exit_code}"
        return MeasuredOutcome.FAILED, said
