# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Every model is measured (8.g, #660). Ollama returns its own timings in the reply body;
this transport records them on the way past, so the chat client is not touched."""

from __future__ import annotations

import math
from collections.abc import Callable, Mapping
from typing import Final
from uuid import UUID, uuid4

from vibey.application.engine.services.interfaces.clock_interface import ClockInterface
from vibey.application.engine.services.interfaces.measurement_port_interface import (
    MeasurementPortInterface,
)
from vibey.domain.engine.models.measured_outcome import MeasuredOutcome
from vibey.domain.engine.models.measured_subject import MeasuredSubject
from vibey.domain.engine.models.measurement import Measurement
from vibey.domain.engine.models.metric import Metric
from vibey.domain.engine.models.reading import Reading
from vibey.domain.engine.models.subject_kind import SubjectKind
from vibey.infrastructure.engine.services.interfaces.measuring_ollama_transport_interface import (
    MeasuringOllamaTransportInterface,
)
from vibey.infrastructure.engine.services.interfaces.ollama_transport_interface import (
    OllamaTransportInterface,
)


class MeasuringOllamaTransport(MeasuringOllamaTransportInterface):
    UNKNOWN_MODEL: Final = "unknown"
    NANOSECONDS: Final = 1e9

    def __init__(
        self,
        inner: OllamaTransportInterface,
        *,
        measurements: MeasurementPortInterface,
        clock: ClockInterface,
        instance: str = "",
        ids: Callable[[], UUID] = uuid4,
    ) -> None:
        self._inner = inner
        self._measurements = measurements
        self._clock = clock
        self._instance = instance
        self._ids = ids

    async def post_json(
        self, url: str, payload: Mapping[str, object], *, timeout: int
    ) -> dict[str, object]:
        """The inner transport's reply, unchanged. A failure to record it propagates."""
        model = self._model(payload.get("model"))
        started = self._clock.now()
        try:
            body = await self._inner.post_json(url, payload, timeout=timeout)
        except Exception as exc:
            timed_out = isinstance(exc, TimeoutError)
            wall = max(0.0, (self._clock.now() - started).total_seconds())
            await self._measurements.record(
                Measurement(
                    measurement_id=self._ids(),
                    subject=MeasuredSubject(SubjectKind.MODEL, model),
                    outcome=MeasuredOutcome.TIMED_OUT if timed_out else MeasuredOutcome.FAILED,
                    started_at=started,
                    ended_at=max(started, self._clock.now()),
                    readings=(Reading(Metric.LATENCY_SECONDS, wall),),
                    instance=self._instance,
                    detail=f"{type(exc).__name__}: {exc}"[: Measurement.MAX_DETAIL_CHARS],
                )
            )
            raise
        ended = max(started, self._clock.now())
        await self._measurements.record(
            Measurement(
                measurement_id=self._ids(),
                subject=MeasuredSubject(SubjectKind.MODEL, model),
                outcome=MeasuredOutcome.OK,
                started_at=started,
                ended_at=ended,
                readings=self._readings(body, (ended - started).total_seconds()),
                instance=self._instance,
                detail=url.rsplit("/", 1)[-1],
            )
        )
        return body

    def _readings(self, body: Mapping[str, object], wall: float) -> tuple[Reading, ...]:
        total = self._number(body.get("total_duration"))
        load = self._number(body.get("load_duration"))
        found = [
            Reading(Metric.LATENCY_SECONDS, wall if total is None else total / self.NANOSECONDS)
        ]
        if load is not None:
            found.append(Reading(Metric.LOAD_SECONDS, load / self.NANOSECONDS))
        for count_key, duration_key, tokens, rate in (
            (
                "prompt_eval_count",
                "prompt_eval_duration",
                Metric.INPUT_TOKENS,
                Metric.PROMPT_TOKENS_PER_SECOND,
            ),
            ("eval_count", "eval_duration", Metric.OUTPUT_TOKENS, Metric.TOKENS_PER_SECOND),
        ):
            count = self._number(body.get(count_key))
            if count is None:
                continue
            found.append(Reading(tokens, count))
            duration = self._number(body.get(duration_key))
            if duration:
                found.append(Reading(rate, count / (duration / self.NANOSECONDS)))
        return tuple(found)

    def _model(self, value: object) -> str:
        if (
            isinstance(value, str)
            and value.strip()
            and len(value) <= MeasuredSubject.MAX_NAME_CHARS
            and all(c >= " " for c in value)
        ):
            return value
        return self.UNKNOWN_MODEL

    @staticmethod
    def _number(value: object) -> float | None:
        if isinstance(value, bool) or not isinstance(value, int | float):
            return None
        return float(value) if math.isfinite(value) and value >= 0 else None
