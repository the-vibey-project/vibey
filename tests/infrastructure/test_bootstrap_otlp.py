# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""build_app composes the OTLP exporter from `[telemetry.otlp]`, and only there.

Hermetic: the factory is replaced by one that returns an exporter over the SDK's in-memory
span exporter and metric reader, so a collector is never contacted."""

from __future__ import annotations

import logging
from collections.abc import Mapping
from typing import Any
from uuid import uuid4

import pytest
from opentelemetry.sdk.metrics.export import InMemoryMetricReader
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from tests.test_bootstrap_surface_timeouts import _database
from vibey.bootstrap import build_app
from vibey.domain.config import OtlpConfig, ProjectConfig, TelemetryConfig, VibeyConfig
from vibey.domain.phase import Phase
from vibey.infrastructure.otel_export import OtlpTelemetryExporter
from vibey.infrastructure.otlp_exporter_factory import OtlpUnavailableError


class _Factory:
    """Stands in for `OtlpExporterFactory`: records what it was asked and hands back an
    in-memory exporter (or raises, or says no)."""

    def __init__(self, *, fail: bool = False) -> None:
        self.fail = fail
        self.calls: list[tuple[OtlpConfig, Mapping[str, str]]] = []
        self.spans = InMemorySpanExporter()
        self.reader = InMemoryMetricReader()
        self.exporter: OtlpTelemetryExporter | None = None

    def create(self, config: OtlpConfig, environ: Mapping[str, str]) -> OtlpTelemetryExporter:
        self.calls.append((config, environ))
        if self.fail:
            raise OtlpUnavailableError("the extra is not installed")
        self.exporter = OtlpTelemetryExporter(
            span_processor=SimpleSpanProcessor(self.spans),
            metric_reader=self.reader,
            service_name=config.service_name,
        )
        return self.exporter


def _config(*, enabled: bool = True, telemetry_enabled: bool = True) -> VibeyConfig:
    return VibeyConfig(
        project=ProjectConfig(name="demo"),
        telemetry=TelemetryConfig(
            enabled=telemetry_enabled, otlp=OtlpConfig(enabled=enabled, service_name="demo-svc")
        ),
    )


@pytest.fixture
def factory(monkeypatch: pytest.MonkeyPatch) -> _Factory:
    made = _Factory()
    monkeypatch.setattr("vibey.bootstrap.OtlpExporterFactory", lambda: made)
    return made


@pytest.mark.asyncio
async def test_off_by_default_nothing_is_built(factory: _Factory) -> None:
    a, b, c, d = _database()
    with a, b, c, d:  # type: ignore[attr-defined]
        async with build_app(config=VibeyConfig(project=ProjectConfig(name="demo"))) as app:
            assert app.telemetry_exporter is None
    assert factory.calls == []


@pytest.mark.asyncio
async def test_enabled_spans_and_metrics_reach_the_exporter_and_it_is_flushed_on_exit(
    factory: _Factory,
) -> None:
    a, b, c, d = _database()
    project = uuid4()
    with a, b, c, d:  # type: ignore[attr-defined]
        async with build_app(config=_config()) as app:
            assert app.telemetry_exporter is factory.exporter
            with app.telemetry_tracer.start_span("job:demo"):
                pass
            app.telemetry_metrics.record_phase_duration(project, 1, Phase.BUILD, 2.0)
            # The repositories report through the same recorder.
            assert app.jobs._telemetry is app.telemetry_metrics
            assert app.gates._telemetry is app.telemetry_metrics
            assert app.ledger._telemetry is app.telemetry_metrics

    (config, environ) = factory.calls[0]
    assert config.service_name == "demo-svc"
    assert environ is not None
    assert [s.name for s in factory.spans.get_finished_spans()] == ["job:demo"]
    data: Any = factory.reader.get_metrics_data()
    names = {m.name for r in data.resource_metrics for s in r.scope_metrics for m in s.metrics}
    assert "vibey.phase.duration" in names


@pytest.mark.asyncio
async def test_the_exporter_is_shut_down_even_when_the_body_raises(factory: _Factory) -> None:
    a, b, c, d = _database()
    with a, b, c, d, pytest.raises(RuntimeError):  # type: ignore[attr-defined]
        async with build_app(config=_config()):
            raise RuntimeError("worker died")
    assert factory.exporter is not None
    assert factory.exporter._stopped is True


@pytest.mark.asyncio
async def test_a_project_that_turned_telemetry_off_exports_nothing(factory: _Factory) -> None:
    a, b, c, d = _database()
    with a, b, c, d:  # type: ignore[attr-defined]
        async with build_app(config=_config(telemetry_enabled=False)) as app:
            assert app.telemetry_exporter is None
    assert factory.calls == []


@pytest.mark.asyncio
async def test_an_exporter_that_cannot_be_built_never_stops_the_app(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    broken = _Factory(fail=True)
    monkeypatch.setattr("vibey.bootstrap.OtlpExporterFactory", lambda: broken)
    a, b, c, d = _database()
    with caplog.at_level(logging.WARNING, logger="vibey.bootstrap"), a, b, c, d:  # type: ignore[attr-defined]
        async with build_app(config=_config()) as app:
            assert app.telemetry_exporter is None
            with app.telemetry_tracer.start_span("still works"):
                pass
            assert [s.name for s in app.telemetry_tracer.get_finished_spans()] == ["still works"]
    assert any("the extra is not installed" in r.getMessage() for r in caplog.records)
