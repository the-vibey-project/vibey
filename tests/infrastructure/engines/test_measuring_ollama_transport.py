# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Every local-model call records the model's timings (#660)."""

import ast
import inspect
from collections.abc import Mapping
from datetime import timedelta
from pathlib import Path

import pytest

from tests.fakes.measurement import InMemoryMeasurements
from tests.fakes.system import FakeClock
from vibey.cli.engine.controllers.main import Main
from vibey.domain.engine.models.measured_outcome import MeasuredOutcome
from vibey.domain.engine.models.metric import Metric
from vibey.domain.engine.models.subject_kind import SubjectKind
from vibey.infrastructure.engine.services.interfaces.measuring_ollama_transport_interface import (
    MeasuringOllamaTransportInterface,
)
from vibey.infrastructure.engine.services.interfaces.ollama_transport_interface import (
    OllamaTransportInterface,
)
from vibey.infrastructure.engine.services.measuring_ollama_transport import (
    MeasuringOllamaTransport,
)

_URL = "http://localhost:11434/api/chat"


class _Inner:
    """Answers with a scripted body, or raises, after two seconds of fake time."""

    def __init__(self, clock: FakeClock, answer: dict[str, object] | Exception) -> None:
        self._clock = clock
        self._answer = answer

    async def post_json(
        self, url: str, payload: Mapping[str, object], *, timeout: int
    ) -> dict[str, object]:
        self._clock.advance(timedelta(seconds=2))
        if isinstance(self._answer, Exception):
            raise self._answer
        return self._answer


def _transport(
    answer: dict[str, object] | Exception,
) -> tuple[MeasuringOllamaTransport, InMemoryMeasurements]:
    clock, sink = FakeClock(), InMemoryMeasurements()
    transport = MeasuringOllamaTransport(
        _Inner(clock, answer), measurements=sink, clock=clock, instance="h1"
    )
    return transport, sink


async def test_ollama_timings_become_model_readings() -> None:
    body: dict[str, object] = {
        "total_duration": 3_000_000_000,
        "load_duration": 500_000_000,
        "prompt_eval_count": 100,
        "prompt_eval_duration": 250_000_000,
        "eval_count": 40,
        "eval_duration": 1_000_000_000,
    }
    transport, sink = _transport(body)

    assert await transport.post_json(_URL, {"model": "gpt-oss:20b"}, timeout=5) is body

    (run,) = sink.of(SubjectKind.MODEL)
    assert (run.subject.name, run.outcome, run.detail) == (
        "gpt-oss:20b",
        MeasuredOutcome.OK,
        "chat",
    )
    assert (run.instance, run.scope) == ("h1", None)
    assert {r.metric: r.value for r in run.readings} == {
        Metric.LATENCY_SECONDS: 3.0,
        Metric.LOAD_SECONDS: 0.5,
        Metric.INPUT_TOKENS: 100,
        Metric.OUTPUT_TOKENS: 40,
        Metric.TOKENS_PER_SECOND: 40.0,
        Metric.PROMPT_TOKENS_PER_SECOND: 400.0,
    }


async def test_missing_timings_fall_back_to_wall_time() -> None:
    transport, sink = _transport({})

    await transport.post_json(_URL, {"model": "m"}, timeout=5)

    (run,) = sink.recorded
    assert {r.metric: r.value for r in run.readings} == {Metric.LATENCY_SECONDS: 2.0}


async def test_malformed_timings_are_skipped() -> None:
    transport, sink = _transport(
        {
            "total_duration": True,
            "load_duration": -1,
            "prompt_eval_count": "40",
            "prompt_eval_duration": float("inf"),
            "eval_count": 40,
            "eval_duration": 0,
        }
    )

    await transport.post_json(_URL, {"model": "m"}, timeout=5)

    (run,) = sink.recorded
    assert {r.metric: r.value for r in run.readings} == {
        Metric.LATENCY_SECONDS: 2.0,
        Metric.OUTPUT_TOKENS: 40,
    }


@pytest.mark.parametrize(
    ("error", "outcome", "detail"),
    [
        (TimeoutError("slow"), MeasuredOutcome.TIMED_OUT, "TimeoutError: slow"),
        (ValueError("bad"), MeasuredOutcome.FAILED, "ValueError: bad"),
    ],
)
async def test_a_failed_call_is_recorded_and_reraised(
    error: Exception, outcome: MeasuredOutcome, detail: str
) -> None:
    transport, sink = _transport(error)

    with pytest.raises(type(error)):
        await transport.post_json(_URL, {"model": "m"}, timeout=5)

    (run,) = sink.recorded
    assert (run.outcome, run.detail) == (outcome, detail)
    assert {r.metric: r.value for r in run.readings} == {Metric.LATENCY_SECONDS: 2.0}


@pytest.mark.parametrize("payload", [{}, {"model": ""}, {"model": 7}, {"model": "a\nb"}])
async def test_a_payload_without_a_model_is_measured_as_unknown(
    payload: dict[str, object],
) -> None:
    transport, sink = _transport({})

    await transport.post_json(_URL, payload, timeout=5)

    assert sink.recorded[0].subject.name == "unknown"


def test_the_transport_satisfies_its_interfaces() -> None:
    transport, _ = _transport({})

    assert isinstance(transport, MeasuringOllamaTransportInterface)
    assert isinstance(transport, OllamaTransportInterface)


def test_every_cli_ollama_client_is_measured() -> None:
    tree = ast.parse(Path(inspect.getfile(Main)).read_text(encoding="utf-8"))

    def transports_of(called: str) -> list[str]:
        return sorted(
            ",".join(ast.unparse(k.value) for k in node.keywords if k.arg == "transport")
            for node in ast.walk(tree)
            if isinstance(node, ast.Call) and ast.unparse(node.func) == called
        )

    measured = "Main._ollama_transport(resources)"
    # DESIGN's two clients, and `_visual_provider`'s own, which takes its caller's.
    assert transports_of("OllamaChatClient.from_environment") == [measured, measured, "transport"]
    assert transports_of("Main._visual_provider") == [measured, measured]
