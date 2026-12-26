# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The worker samples which local models are resident (#661)."""

import ast
import inspect
import json
from pathlib import Path
from typing import Any

import pytest

from tests.fakes.system import FakeClock
from vibey.application.engine.services.interfaces.measurement_source_interface import (
    MeasurementSourceInterface,
)
from vibey.cli.engine.controllers.main import Main
from vibey.domain.engine.models.config_error import ConfigError
from vibey.domain.engine.models.measured_outcome import MeasuredOutcome
from vibey.domain.engine.models.metric import Metric
from vibey.domain.engine.models.subject_kind import SubjectKind
from vibey.infrastructure.engine.services.interfaces.ollama_residency_sampler_interface import (
    OllamaResidencySamplerInterface,
)
from vibey.infrastructure.engine.services.ollama_residency_sampler import OllamaResidencySampler


class _Reply:
    def __init__(self, body: object) -> None:
        self._body = json.dumps(body).encode()

    def __enter__(self) -> "_Reply":
        return self

    def __exit__(self, *exc: object) -> None:
        return None

    def read(self) -> bytes:
        return self._body


class _Opener:
    def __init__(self, body: object) -> None:
        self._body = body
        self.asked: list[tuple[str, str, int]] = []

    def __call__(self, request: Any, timeout: int) -> _Reply:
        self.asked.append((request.full_url, request.get_method(), timeout))
        return _Reply(self._body)


def _sampler(body: object, **kwargs: Any) -> OllamaResidencySampler:
    return OllamaResidencySampler(
        "http://localhost:11434/", clock=FakeClock(), opener=_Opener(body), **kwargs
    )


async def test_each_resident_model_reports_its_memory() -> None:
    body = {"models": [{"name": "gpt-oss:20b", "size": 14067000000, "size_vram": 14000000000}]}

    model, total = await _sampler(body, instance="h1").collect()

    assert (model.subject.kind, model.subject.name) == (SubjectKind.MODEL, "gpt-oss:20b")
    assert (model.outcome, model.instance) == (MeasuredOutcome.SAMPLED, "h1")
    assert {r.metric: r.value for r in model.readings} == {
        Metric.MEMORY_BYTES: 14067000000,
        Metric.VRAM_BYTES: 14000000000,
    }
    assert total.subject.name == "ollama:resident"
    assert [(r.metric, r.value) for r in total.readings] == [(Metric.COUNT, 1)]


async def test_an_empty_runtime_reports_zero_resident() -> None:
    (total,) = await _sampler({"models": []}).collect()

    assert [(r.metric, r.value) for r in total.readings] == [(Metric.COUNT, 0)]


async def test_malformed_entries_are_skipped_or_read_partially() -> None:
    body = {
        "models": [
            "nonsense",
            {"size": 1},
            {"name": "a\nb"},
            {"model": "m", "size": True, "size_vram": -1},
        ]
    }

    model, total = await _sampler(body).collect()

    assert (model.subject.name, model.readings) == ("m", ())
    assert total.readings[0].value == 1


@pytest.mark.parametrize("url", ["file:///etc/passwd", "http://", "localhost:11434"])
def test_a_non_http_endpoint_is_refused(url: str) -> None:
    with pytest.raises(ConfigError):
        OllamaResidencySampler(url, clock=FakeClock())


@pytest.mark.parametrize("body", [{}, {"models": "none"}, []])
async def test_a_body_without_models_is_an_error(body: object) -> None:
    with pytest.raises(ValueError, match="no models list"):
        await _sampler(body).collect()


async def test_the_sampler_asks_ps_with_a_get() -> None:
    opener = _Opener({"models": []})
    sampler = OllamaResidencySampler(
        "http://localhost:11434/", clock=FakeClock(), opener=opener, timeout=7
    )

    await sampler.collect()

    assert opener.asked == [("http://localhost:11434/api/ps", "GET", 7)]


async def test_nothing_is_asked_while_no_local_engine_is_on() -> None:
    opener = _Opener({"models": []})
    sampler = OllamaResidencySampler(
        "http://localhost:11434", clock=FakeClock(), opener=opener, enabled=lambda: False
    )

    assert await sampler.collect() == ()
    assert opener.asked == []


def test_the_sampler_satisfies_its_interfaces() -> None:
    sampler = _sampler({"models": []})

    assert sampler.name == "ollama.ps"
    assert isinstance(sampler, MeasurementSourceInterface)
    assert isinstance(sampler, OllamaResidencySamplerInterface)


def test_the_worker_samples_residency_only_with_a_local_engine() -> None:
    tree = ast.parse(Path(inspect.getfile(Main)).read_text(encoding="utf-8"))
    (call,) = (
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.Call) and ast.unparse(node.func) == "OllamaResidencySampler"
    )
    keywords = {k.arg: ast.unparse(k.value) for k in call.keywords}
    switched_on = [
        ast.unparse(node.test)
        for node in ast.walk(tree)
        if isinstance(node, ast.If) and "local_engines_on.set()" in ast.unparse(node)
    ]

    assert keywords["enabled"] == "local_engines_on.is_set"
    assert "local.enabled_engines" in switched_on
