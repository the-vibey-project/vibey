# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""PDF action stripping and the App Insights telemetry manager.

Both modules exist to be optional: the PDF scrubber must pass a malformed document
through untouched rather than fail a report, and the telemetry manager must fall back to
plain logging whenever Azure Monitor is absent or misconfigured.
"""

from __future__ import annotations

import importlib
import logging
import sys
from types import SimpleNamespace

import pytest

from vibey.infrastructure.bootstrap.services.bootstrap_logger import BootstrapLogger
from vibey.infrastructure.bootstrap.services.counters import Counters
from vibey.infrastructure.bootstrap.services.pdf_safety import PdfSafety
from vibey.infrastructure.bootstrap.services.telemetry_manager import TelemetryManager

# ═══════════════════════════════════════════════════════════ pdf_safety


class Hostile(dict):
    """A PDF dictionary that raises on the key nobody should be able to delete."""

    def __contains__(self, key) -> bool:
        if key == "/AA":
            raise RuntimeError("indirect object is unresolvable")
        return super().__contains__(key)


def reader(root=None, pages=()) -> SimpleNamespace:
    return SimpleNamespace(trailer={"/Root": root if root is not None else {}}, pages=list(pages))


class Annotation:
    """An indirect reference resolving to `target`, or raising it."""

    def __init__(self, target: object) -> None:
        self.target = target

    def get_object(self) -> object:
        if isinstance(self.target, Exception):
            raise self.target
        return self.target

    def __contains__(self, key: str) -> bool:
        return False


def test_stripping_nothing_removes_nothing():
    assert PdfSafety._strip_keys(None, ("/A",)) == 0


def test_a_key_that_cannot_be_read_is_skipped_and_the_rest_still_go():
    obj = Hostile({"/A": 1, "/AA": 2})
    assert PdfSafety._strip_keys(obj, ("/A", "/AA")) == 1
    assert "/A" not in obj


def test_acroform_field_actions_are_stripped():
    Counters._reset_counters()
    field = {"/A": "javascript:evil", "/AA": {}}
    root = {"/AcroForm": {"/Fields": [field]}}
    PdfSafety.sanitize_pdf_for_passthrough(reader(root=root))
    assert field == {}
    assert Counters.counter_snapshot()["pdf.sanitized.actions_stripped"] == 1


def test_a_field_that_cannot_be_scrubbed_does_not_stop_the_others():
    good = {"/A": 1}
    root = {"/AcroForm": {"/Fields": [Hostile({"/AA": 1}), good]}}
    PdfSafety.sanitize_pdf_for_passthrough(reader(root=root))
    assert good == {}


def test_annotation_actions_are_stripped_through_the_indirect_reference():
    target = {"/A": "https://evil.example.com", "/AA": {}}
    page = {"/Annots": [Annotation(target)]}
    PdfSafety.sanitize_pdf_for_passthrough(reader(pages=[page]))
    assert target == {}


def test_an_annotation_that_cannot_be_resolved_is_scrubbed_directly():
    page = {"/Annots": [Annotation(RuntimeError("broken xref"))]}
    scrubbed = reader(pages=[page])
    assert PdfSafety.sanitize_pdf_for_passthrough(scrubbed) is scrubbed  # returned, not raised


def test_a_page_that_cannot_be_read_does_not_stop_the_next_one():
    class BadPage:
        def __contains__(self, key):
            raise RuntimeError("page object is corrupt")

    good = {"/AA": 1}
    PdfSafety.sanitize_pdf_for_passthrough(reader(pages=[BadPage(), good]))
    assert good == {}


def test_a_scrub_that_fails_outright_passes_the_document_through(caplog):
    def counters_down(name: str) -> None:
        raise RuntimeError("counters are down")

    r = reader(root={"/OpenAction": 1})
    with caplog.at_level(logging.ERROR):
        assert PdfSafety.sanitize_pdf_for_passthrough(r, bump=counters_down) is r
    assert "passing through" in caplog.text


# ═══════════════════════════════════════════════════════════ telemetry


@pytest.fixture
def manager():
    return TelemetryManager()


def test_configuring_twice_is_a_no_op_unless_reconfiguration_is_asked_for(manager):
    manager._configured = True
    assert manager.configure() is True


def test_without_a_connection_string_it_falls_back_to_basic_logging(manager, monkeypatch, caplog):
    """Telemetry nobody configured is not a fault: basic logging, and no warning."""
    monkeypatch.delenv("APPLICATIONINSIGHTS_CONNECTION_STRING", raising=False)
    with caplog.at_level(logging.WARNING):
        assert manager.configure() is True
    assert manager.tracer is None
    assert not [r for r in caplog.records if r.levelno >= logging.WARNING]


class Monitor:
    """`configure_azure_monitor`, recording each call, or raising `error`."""

    def __init__(self, error: Exception | None = None) -> None:
        self.error = error
        self.calls: list[dict[str, object]] = []

    def __call__(self, **kwargs: object) -> None:
        self.calls.append(kwargs)
        if self.error is not None:
            raise self.error


class Tracer:
    """The trace API, its one tracer, and the spans started on it."""

    def __init__(self) -> None:
        self.spans: list[tuple[str, object]] = []

    def get_tracer(self, name: str) -> Tracer:
        return self

    def start_span(self, name: str, attributes: object = None) -> object:
        self.spans.append((name, attributes))
        return self.spans[-1]


class Instrumentor:
    """An Azure Functions instrumentor class that counts `instrument` calls."""

    instrumented = 0

    def instrument(self) -> None:
        type(self).instrumented += 1


@pytest.fixture
def unwarned():
    """The once-per-process warning flag, as a fresh process has it."""
    warned = TelemetryManager._missing_package_warned
    TelemetryManager._missing_package_warned = False
    yield
    TelemetryManager._missing_package_warned = warned


@pytest.fixture
def bootstrap_phase():
    """Sets whether the process is past bootstrap-logging configuration."""
    configured = BootstrapLogger._configured

    def set_phase(value: bool) -> None:
        BootstrapLogger._configured = value

    yield set_phase
    BootstrapLogger._configured = configured


def test_without_the_azure_monitor_extra_it_falls_back_to_basic_logging(unwarned):
    manager = TelemetryManager(telemetry_available=False)
    assert manager.configure(connection_string="InstrumentationKey=k") is True
    assert manager.tracer is None


def test_configured_telemetry_without_its_package_warns_once_per_process(unwarned, caplog):
    """A connection string asks for telemetry the base install cannot send: that is worth
    a warning, but one -- not one per manager, and not one per `vibey` command's import."""
    with caplog.at_level(logging.WARNING):
        for _ in range(2):
            manager = TelemetryManager(telemetry_available=False)
            assert manager.configure(connection_string="InstrumentationKey=k") is True

    warnings = [r for r in caplog.records if r.levelno >= logging.WARNING]
    assert len(warnings) == 1
    assert "connection string is configured" in warnings[0].getMessage()
    assert "vibey-engine[azure]" in warnings[0].getMessage()
    assert warnings[0].name == "vibey.infrastructure.bootstrap.services.telemetry_manager"


def test_a_full_configuration_instruments_functions_and_gets_a_tracer():
    monitor, tracer = Monitor(), Tracer()
    before = Instrumentor.instrumented
    manager = TelemetryManager(
        telemetry_available=True,
        configure_monitor=monitor,
        trace_api=tracer,
        functions_instrumentor=Instrumentor,
    )

    assert manager.configure(connection_string="InstrumentationKey=k") is True
    assert len(monitor.calls) == 1
    assert Instrumentor.instrumented == before + 1
    assert manager.tracer is tracer


def test_a_configuration_failure_still_leaves_logging_working():
    manager = TelemetryManager(
        telemetry_available=True,
        configure_monitor=Monitor(RuntimeError("bad connection string")),
    )
    assert manager.configure(connection_string="InstrumentationKey=k") is True
    assert manager._configured is True


def test_a_successful_upgrade_from_config_is_reported(monkeypatch):
    monkeypatch.delenv("APPLICATIONINSIGHTS_CONNECTION_STRING", raising=False)

    class SecretOnly:
        def get_value(self, name: str) -> None:
            return None

        def get_secret_value(self, name: str) -> str:
            return "InstrumentationKey=k"

    manager = TelemetryManager(
        telemetry_available=True, configure_monitor=Monitor(), trace_api=Tracer()
    )
    assert manager.try_upgrade_from_config(SecretOnly()) is True


def test_the_transition_message_names_app_insights_once_a_tracer_exists(
    manager, bootstrap_phase, caplog
):
    bootstrap_phase(True)
    manager.tracer = Tracer()
    with caplog.at_level(logging.INFO):
        manager._configure_logging()
    assert "with App Insights" in caplog.text


def test_a_span_is_created_only_when_telemetry_is_really_available():
    manager = TelemetryManager(telemetry_available=True)
    tracer = Tracer()
    manager.tracer = tracer
    span = manager.create_span("op", {"k": "v"})
    assert span == ("op", {"k": "v"})
    assert tracer.spans == [span]


def test_the_module_degrades_when_azure_monitor_is_not_installed(monkeypatch, caplog):
    """Reimport the module with the optional imports made to fail."""
    for name in (
        "azure.monitor.opentelemetry",
        "opentelemetry",
        "opentelemetry.instrumentation.azure_functions",
    ):
        monkeypatch.setitem(sys.modules, name, None)

    saved = sys.modules.pop("vibey.infrastructure.bootstrap.services.telemetry_manager")
    try:
        with caplog.at_level(logging.DEBUG):
            degraded = importlib.import_module(
                "vibey.infrastructure.bootstrap.services.telemetry_manager"
            )
        assert degraded.TelemetryManager.TELEMETRY_AVAILABLE is False
        assert degraded.TelemetryManager.AZURE_FUNCTIONS_INSTRUMENTOR_AVAILABLE is False
        # Said at debug level, on the module's own logger: a base install that never asked
        # for Azure telemetry printed `WARNING:root:...` on every `vibey` command.
        said = [r for r in caplog.records if "not available" in r.getMessage()]
        assert [r.levelno for r in said] == [logging.DEBUG]
        assert said[0].name == "vibey.infrastructure.bootstrap.services.telemetry_manager"
    finally:
        sys.modules["vibey.infrastructure.bootstrap.services.telemetry_manager"] = saved


def test_the_module_uses_the_functions_instrumentor_when_it_is_installed(monkeypatch):
    """The instrumentor is not published standalone, so stand one in and reimport."""
    stub = type(sys)("opentelemetry.instrumentation.azure_functions")
    stub.AzureFunctionsInstrumentor = Instrumentor
    monkeypatch.setitem(sys.modules, "opentelemetry.instrumentation.azure_functions", stub)

    saved = sys.modules.pop("vibey.infrastructure.bootstrap.services.telemetry_manager")
    try:
        reimported = importlib.import_module(
            "vibey.infrastructure.bootstrap.services.telemetry_manager"
        )
        assert reimported.TelemetryManager.AZURE_FUNCTIONS_INSTRUMENTOR_AVAILABLE is True
        assert reimported.TelemetryManager.AzureFunctionsInstrumentor is Instrumentor

        before = Instrumentor.instrumented
        manager = reimported.TelemetryManager(
            telemetry_available=True, configure_monitor=Monitor(), trace_api=Tracer()
        )
        manager.configure(connection_string="InstrumentationKey=k")
        assert Instrumentor.instrumented == before + 1
    finally:
        sys.modules["vibey.infrastructure.bootstrap.services.telemetry_manager"] = saved


def test_a_full_configuration_without_the_functions_instrumentor_still_gets_a_tracer():
    monitor, tracer = Monitor(), Tracer()
    manager = TelemetryManager(
        telemetry_available=True, configure_monitor=monitor, trace_api=tracer
    )

    assert manager.configure(connection_string="InstrumentationKey=k") is True
    assert len(monitor.calls) == 1
    assert manager.tracer is tracer


def test_logging_setup_tolerates_a_bad_level_no_handlers_and_no_bootstrap_phase(
    manager, monkeypatch, bootstrap_phase
):
    """An unknown LOG_LEVEL leaves the root level alone; with no root handlers there is
    nothing to re-format; and outside the bootstrap phase there is nothing to announce."""
    root = logging.getLogger()
    saved_handlers, saved_level = root.handlers.copy(), root.level
    monkeypatch.setenv("LOG_LEVEL", "NOT_A_LEVEL")
    bootstrap_phase(False)
    root.handlers[:] = []
    root.setLevel(logging.ERROR)
    try:
        manager._configure_logging()
        assert root.level == logging.ERROR
        assert root.handlers == []
    finally:
        root.handlers[:] = saved_handlers
        root.setLevel(saved_level)
