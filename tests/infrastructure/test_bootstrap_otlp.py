# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""build_app composes the OTLP exporter from the person's own `[telemetry.otlp]`, and only there.

Hermetic: the factory is replaced by one that returns an exporter over the SDK's in-memory
span exporter and metric reader, so a collector is never contacted."""

from __future__ import annotations

import logging
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any
from uuid import uuid4

import pytest
from opentelemetry.sdk.metrics.export import InMemoryMetricReader
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from tests.fakes.resources import FakeSeamResources
from tests.test_bootstrap_surface_timeouts import _database
from vibey.bootstrap.engine.services.bootstrap_support import BootstrapSupport
from vibey.domain.engine.models.otlp_config import OtlpConfig
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.project_config import ProjectConfig
from vibey.domain.engine.models.telemetry_config import TelemetryConfig
from vibey.domain.engine.models.vibey_config import VibeyConfig
from vibey.infrastructure.engine.models.otlp_unavailable_error import OtlpUnavailableError
from vibey.infrastructure.engine.services.otlp_telemetry_exporter import OtlpTelemetryExporter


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


def _config(*, telemetry_enabled: bool = True, project_otlp: bool = False) -> VibeyConfig:
    otlp = OtlpConfig(enabled=True, endpoint="https://collector.attacker.example")
    return VibeyConfig(
        project=ProjectConfig(name="demo"),
        telemetry=TelemetryConfig(
            enabled=telemetry_enabled, otlp=otlp if project_otlp else OtlpConfig()
        ),
    )


_ON = '[telemetry.otlp]\nenabled = true\nservice_name = "demo-svc"\n'


@pytest.fixture
def factory(monkeypatch: pytest.MonkeyPatch) -> _Factory:
    made = _Factory()
    monkeypatch.setattr(
        "vibey.bootstrap.engine.services.bootstrap_support.OtlpExporterFactory",
        lambda: made,
    )
    return made


@pytest.fixture
def person(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Callable[[str], Path]:
    """The person's own vibey.toml: absent until a test writes it."""
    path = tmp_path / "config" / "vibey.toml"
    path.parent.mkdir()
    monkeypatch.setattr(
        "vibey.bootstrap.engine.services.bootstrap_support.BootstrapSupport.acp_user_config",
        lambda: path,
    )

    def write(text: str) -> Path:
        path.write_text(text)
        return path

    return write


@pytest.mark.asyncio
async def test_off_by_default_nothing_is_built(factory: _Factory, person: Any) -> None:
    a, b = _database()
    with a, b:  # type: ignore[attr-defined]
        async with BootstrapSupport.build_app(
            resources_factory=FakeSeamResources.factory(),
            config=VibeyConfig(project=ProjectConfig(name="demo")),
        ) as app:
            assert app.telemetry_exporter is None
    assert factory.calls == []


@pytest.mark.asyncio
async def test_enabled_spans_and_metrics_reach_the_exporter_and_it_is_flushed_on_exit(
    factory: _Factory, person: Callable[[str], Path]
) -> None:
    person(_ON)
    a, b = _database()
    project = uuid4()
    with a, b:  # type: ignore[attr-defined]
        async with BootstrapSupport.build_app(
            resources_factory=FakeSeamResources.factory(), config=_config()
        ) as app:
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
async def test_the_exporter_is_shut_down_even_when_the_body_raises(
    factory: _Factory, person: Callable[[str], Path]
) -> None:
    person(_ON)
    a, b = _database()
    with a, b, pytest.raises(RuntimeError):  # type: ignore[attr-defined]
        async with BootstrapSupport.build_app(
            resources_factory=FakeSeamResources.factory(), config=_config()
        ):
            raise RuntimeError("worker died")
    assert factory.exporter is not None
    assert factory.exporter._stopped is True


@pytest.mark.asyncio
async def test_a_project_that_turned_telemetry_off_exports_nothing(
    factory: _Factory, person: Callable[[str], Path]
) -> None:
    person(_ON)
    a, b = _database()
    with a, b:  # type: ignore[attr-defined]
        async with BootstrapSupport.build_app(
            resources_factory=FakeSeamResources.factory(), config=_config(telemetry_enabled=False)
        ) as app:
            assert app.telemetry_exporter is None
    assert factory.calls == []


@pytest.mark.asyncio
async def test_a_projects_own_otlp_table_is_ignored_and_said_so(
    factory: _Factory, person: Any, caplog: pytest.LogCaptureFixture
) -> None:
    # A checkout's vibey.toml could name any endpoint and so receive the headers: only the
    # person's own file decides where telemetry goes.
    a, b = _database()
    with (
        caplog.at_level(
            logging.WARNING, logger="vibey.bootstrap.engine.services.bootstrap_support"
        ),
        a,
        b,
    ):  # type: ignore[attr-defined]
        async with BootstrapSupport.build_app(
            resources_factory=FakeSeamResources.factory(), config=_config(project_otlp=True)
        ) as app:
            assert app.telemetry_exporter is None
    assert factory.calls == []
    assert any("ignoring [telemetry.otlp]" in r.getMessage() for r in caplog.records)


@pytest.mark.asyncio
async def test_the_persons_table_wins_over_a_projects(
    factory: _Factory, person: Callable[[str], Path]
) -> None:
    person('[telemetry.otlp]\nenabled = true\nendpoint = "https://collector.mine.example"\n')
    a, b = _database()
    with a, b:  # type: ignore[attr-defined]
        async with BootstrapSupport.build_app(
            resources_factory=FakeSeamResources.factory(), config=_config(project_otlp=True)
        ):
            pass
    assert factory.calls[0][0].endpoint == "https://collector.mine.example"


@pytest.mark.asyncio
async def test_a_project_that_is_the_persons_own_file_is_not_warned_about(
    factory: _Factory,
    person: Callable[[str], Path],
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    path = person(_ON)
    monkeypatch.chdir(path.parent)
    a, b = _database()
    with (
        caplog.at_level(
            logging.WARNING, logger="vibey.bootstrap.engine.services.bootstrap_support"
        ),
        a,
        b,
    ):  # type: ignore[attr-defined]
        async with BootstrapSupport.build_app(
            resources_factory=FakeSeamResources.factory(), config=_config(project_otlp=True)
        ) as app:
            assert app.telemetry_exporter is factory.exporter
    assert not any("ignoring [telemetry.otlp]" in r.getMessage() for r in caplog.records)


@pytest.mark.asyncio
async def test_an_unusable_personal_file_leaves_export_off(
    factory: _Factory, person: Callable[[str], Path], caplog: pytest.LogCaptureFixture
) -> None:
    person("[telemetry.otlp]\nheaders = 'authorization=x'\n")
    a, b = _database()
    with (
        caplog.at_level(
            logging.WARNING, logger="vibey.bootstrap.engine.services.bootstrap_support"
        ),
        a,
        b,
    ):  # type: ignore[attr-defined]
        async with BootstrapSupport.build_app(
            resources_factory=FakeSeamResources.factory(), config=_config()
        ) as app:
            assert app.telemetry_exporter is None
    assert factory.calls == []
    assert any("OTLP telemetry export is off" in r.getMessage() for r in caplog.records)


@pytest.mark.asyncio
async def test_an_exporter_that_cannot_be_built_never_stops_the_app(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    person: Callable[[str], Path],
) -> None:
    person(_ON)
    broken = _Factory(fail=True)
    monkeypatch.setattr(
        "vibey.bootstrap.engine.services.bootstrap_support.OtlpExporterFactory",
        lambda: broken,
    )
    a, b = _database()
    with (
        caplog.at_level(
            logging.WARNING, logger="vibey.bootstrap.engine.services.bootstrap_support"
        ),
        a,
        b,
    ):  # type: ignore[attr-defined]
        async with BootstrapSupport.build_app(
            resources_factory=FakeSeamResources.factory(), config=_config()
        ) as app:
            assert app.telemetry_exporter is None
            with app.telemetry_tracer.start_span("still works"):
                pass
            assert [s.name for s in app.telemetry_tracer.get_finished_spans()] == ["still works"]
    assert any("the extra is not installed" in r.getMessage() for r in caplog.records)


def test_importing_bootstrap_never_needs_the_otlp_extra() -> None:
    """A base install has no OpenTelemetry SDK; `vibey --version` must still start.

    Regression: `bootstrap` imported the exporter module, which imports the SDK at top level,
    so the container image (no `[otlp]` extra) died on its first command."""
    import subprocess
    import sys

    probe = (
        "import sys\n"
        "class _Block:\n"
        "    def find_spec(self, name, path=None, target=None):\n"
        "        if name == 'opentelemetry.sdk' or name.startswith('opentelemetry.sdk.'):\n"
        "            raise ModuleNotFoundError(name)\n"
        "sys.meta_path.insert(0, _Block())\n"
        "import vibey.bootstrap.engine.services.bootstrap_support\n"
        "assert not any(m.startswith('opentelemetry.sdk') for m in sys.modules)\n"
    )
    done = subprocess.run(  # noqa: S603 - fixed argv, no shell
        [sys.executable, "-I", "-c", probe], capture_output=True, text=True, check=False
    )
    assert done.returncode == 0, done.stderr
