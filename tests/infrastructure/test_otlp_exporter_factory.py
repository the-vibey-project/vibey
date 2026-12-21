# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`[telemetry.otlp]` -> a live exporter, or none. No collector is contacted: the SDK exporter
classes are replaced by recorders, and the one real-object test only constructs them."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

import pytest
from opentelemetry.sdk.metrics.export import MetricExporter, MetricExportResult, MetricsData
from opentelemetry.sdk.trace import ReadableSpan
from opentelemetry.sdk.trace.export import SpanExporter, SpanExportResult

from vibey.domain.engine.models.otlp_config import OtlpConfig
from vibey.infrastructure.engine.models.otlp_unavailable_error import OtlpUnavailableError
from vibey.infrastructure.engine.services.otlp_exporter_factory import OtlpExporterFactory
from vibey.infrastructure.engine.services.otlp_header_parser import OtlpHeaderParser


class _Spans(SpanExporter):
    def __init__(self, **kwargs: Any) -> None:
        self.kwargs = kwargs

    def export(self, spans: Sequence[ReadableSpan]) -> SpanExportResult:
        return SpanExportResult.SUCCESS

    def shutdown(self) -> None:
        return None


class _Metrics(MetricExporter):
    def __init__(self, **kwargs: Any) -> None:
        super().__init__()
        self.kwargs = kwargs

    def export(
        self, metrics_data: MetricsData, timeout_millis: float = 10_000, **kwargs: Any
    ) -> MetricExportResult:
        return MetricExportResult.SUCCESS

    def force_flush(self, timeout_millis: float = 10_000) -> bool:
        return True

    def shutdown(self, timeout_millis: float = 30_000, **kwargs: Any) -> None:
        return None


class _Loader:
    """Hands the factory recorders in place of the SDK's exporter classes."""

    def __init__(self) -> None:
        self.requested: list[tuple[str, str]] = []
        self.made: dict[str, Any] = {}

    def __call__(self, module: str, name: str) -> type:
        self.requested.append((module, name))
        base = _Spans if "Span" in name else _Metrics

        class Recorder(base):  # type: ignore[valid-type, misc]
            def __init__(inner, **kwargs: Any) -> None:
                super().__init__(**kwargs)
                self.made[name] = inner

        return Recorder


def _make(config: OtlpConfig, environ: Mapping[str, str] | None = None) -> _Loader:
    loader = _Loader()
    exporter = OtlpExporterFactory(loader=loader).create(config, environ or {})
    assert exporter is not None
    exporter.shutdown()
    return loader


def test_a_disabled_exporter_is_none_and_imports_nothing() -> None:
    loader = _Loader()
    assert OtlpExporterFactory(loader=loader).create(OtlpConfig(), {}) is None
    assert loader.requested == []


def test_http_appends_the_signal_paths_to_the_base_url() -> None:
    loader = _make(
        OtlpConfig(enabled=True, endpoint="https://collector.example:4318/", timeout_seconds=4)
    )
    assert loader.requested == [
        ("opentelemetry.exporter.otlp.proto.http.trace_exporter", "OTLPSpanExporter"),
        ("opentelemetry.exporter.otlp.proto.http.metric_exporter", "OTLPMetricExporter"),
    ]
    assert loader.made["OTLPSpanExporter"].kwargs == {
        "endpoint": "https://collector.example:4318/v1/traces",
        "timeout": 4,
    }
    assert loader.made["OTLPMetricExporter"].kwargs == {
        "endpoint": "https://collector.example:4318/v1/metrics",
        "timeout": 4,
    }


def test_grpc_takes_the_url_as_given_and_is_insecure_only_for_http() -> None:
    plain = _make(OtlpConfig(enabled=True, endpoint="http://collector:4317", protocol="grpc"))
    assert plain.requested[0] == (
        "opentelemetry.exporter.otlp.proto.grpc.trace_exporter",
        "OTLPSpanExporter",
    )
    assert plain.made["OTLPSpanExporter"].kwargs == {
        "endpoint": "http://collector:4317",
        "insecure": True,
        "timeout": 10,
    }
    tls = _make(OtlpConfig(enabled=True, endpoint="https://collector:4317", protocol="grpc"))
    assert tls.made["OTLPMetricExporter"].kwargs["insecure"] is False


def test_no_endpoint_leaves_the_sdks_own_resolution_alone() -> None:
    for protocol in ("http/protobuf", "grpc"):
        loader = _make(OtlpConfig(enabled=True, protocol=protocol))
        assert loader.made["OTLPSpanExporter"].kwargs == {"timeout": 10}


def test_headers_come_from_the_named_environment_variable_only() -> None:
    loader = _make(
        OtlpConfig(enabled=True, headers_env="OTEL_MY_HEADERS"),
        {"OTEL_MY_HEADERS": "authorization=Bearer%20abc, x-team = vibey ,", "OTHER": "no=thanks"},
    )
    expected = {"authorization": "Bearer abc", "x-team": "vibey"}
    assert loader.made["OTLPSpanExporter"].kwargs["headers"] == expected
    assert loader.made["OTLPMetricExporter"].kwargs["headers"] == expected


def test_an_unset_or_blank_headers_variable_sends_no_headers() -> None:
    assert "headers" not in _make(OtlpConfig(enabled=True), {}).made["OTLPSpanExporter"].kwargs
    blank = _make(OtlpConfig(enabled=True), {"OTEL_EXPORTER_OTLP_HEADERS": "  "})
    assert "headers" not in blank.made["OTLPSpanExporter"].kwargs


def test_a_malformed_header_is_refused_without_echoing_the_value() -> None:
    with pytest.raises(OtlpUnavailableError) as error:
        OtlpExporterFactory(loader=_Loader()).create(
            OtlpConfig(enabled=True), {"OTEL_EXPORTER_OTLP_HEADERS": "no-equals-sign-here"}
        )
    assert "OTEL_EXPORTER_OTLP_HEADERS" in str(error.value)
    assert "no-equals-sign-here" not in str(error.value)


def test_a_missing_sdk_package_names_the_extra() -> None:
    def absent(module: str, name: str) -> type:
        raise ImportError(module)

    with pytest.raises(OtlpUnavailableError, match=r"vibey-engine\[otlp\]"):
        OtlpExporterFactory(loader=absent).create(OtlpConfig(enabled=True), {})


def test_the_default_loader_builds_real_sdk_exporters_for_both_protocols() -> None:
    # Construction only: neither exporter connects until it has something to send.
    for protocol in ("http/protobuf", "grpc"):
        exporter = OtlpExporterFactory().create(
            OtlpConfig(enabled=True, endpoint="http://127.0.0.1:9", protocol=protocol), {}
        )
        assert exporter is not None
        exporter.shutdown()


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        (None, {}),
        ("", {}),
        ("a=b", {"a": "b"}),
        ("a=b=c", {"a": "b=c"}),
        (" a = 1 , b=2 ", {"a": "1", "b": "2"}),
        ("a=%2Fx%3D", {"a": "/x="}),
    ],
)
def test_header_parsing(raw: str | None, expected: dict[str, str]) -> None:
    assert OtlpHeaderParser().parse(raw, source="VAR") == expected


@pytest.mark.parametrize("raw", ["novalue", "=v", "a=b,junk"])
def test_header_parsing_refuses_a_pair_without_a_name_or_equals(raw: str) -> None:
    with pytest.raises(OtlpUnavailableError, match="VAR"):
        OtlpHeaderParser().parse(raw, source="VAR")


def test_headers_are_refused_over_plain_http_beyond_this_machine() -> None:
    headers = {"OTEL_EXPORTER_OTLP_HEADERS": "authorization=Bearer abc"}
    with pytest.raises(OtlpUnavailableError) as error:
        OtlpExporterFactory(loader=_Loader()).create(
            OtlpConfig(enabled=True, endpoint="http://collector.example:4318"), headers
        )
    assert "collector.example" in str(error.value)
    assert "abc" not in str(error.value)


def test_headers_may_travel_over_https_or_to_loopback() -> None:
    headers = {"OTEL_EXPORTER_OTLP_HEADERS": "authorization=Bearer abc"}
    for endpoint in ("https://collector.example:4318", "http://localhost:4318", "http://127.0.0.1"):
        loader = _make(OtlpConfig(enabled=True, endpoint=endpoint), headers)
        assert loader.made["OTLPSpanExporter"].kwargs["headers"] == {"authorization": "Bearer abc"}


def test_plain_http_to_a_remote_host_is_fine_when_no_headers_are_sent() -> None:
    loader = _make(OtlpConfig(enabled=True, endpoint="http://collector.example:4318"), {})
    assert "headers" not in loader.made["OTLPSpanExporter"].kwargs
