# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Builds the OTLP exporter `[telemetry.otlp]` declares: the SDK's OTLP span and metric
exporters on the chosen wire protocol, behind a batching span processor and a periodic metric
reader. Nothing is imported or built unless the table is `enabled`, so a base install that
leaves it off never needs the OpenTelemetry SDK (the `vibey-engine[otlp]` extra).

Secrets stay out of the file: request headers come from the environment variable
`headers_env` names, never from `vibey.toml`, and an error here never quotes a header value.
"""

from __future__ import annotations

import importlib
from collections.abc import Callable, Mapping
from typing import TYPE_CHECKING, Any
from urllib.parse import unquote, urlsplit

from vibey.domain.engine.config import OtlpConfig
from vibey.domain.engine.errors import VibeyError
from vibey.infrastructure.engine.interfaces.otlp_exporter_factory_interface import (
    OtlpExporterFactoryInterface,
    OtlpHeaderParserInterface,
)

if TYPE_CHECKING:
    from vibey.infrastructure.engine.otel_export import OtlpTelemetryExporter

_HTTP = "http/protobuf"
_PACKAGES = {
    _HTTP: "opentelemetry.exporter.otlp.proto.http",
    "grpc": "opentelemetry.exporter.otlp.proto.grpc",
}


class OtlpUnavailableError(VibeyError):
    """The exporter is switched on but cannot be built: its package is missing, or its
    headers are malformed. The caller logs it and runs without export; it never stops a
    worker."""


class OtlpHeaderParser(OtlpHeaderParserInterface):
    def parse(self, raw: str | None, *, source: str) -> dict[str, str]:
        headers: dict[str, str] = {}
        for pair in (raw or "").split(","):
            if not pair.strip():
                continue
            name, separator, value = pair.partition("=")
            if not separator or not name.strip():
                # Name the variable, never its contents: the value is a credential.
                raise OtlpUnavailableError(
                    f"{source} is not a comma-separated list of name=value headers"
                )
            headers[name.strip()] = unquote(value.strip())
        return headers


def _import(module: str, name: str) -> type:
    cls: type = getattr(importlib.import_module(module), name)
    return cls


_LOOPBACK = frozenset({"localhost", "127.0.0.1", "::1"})


class OtlpExporterFactory(OtlpExporterFactoryInterface):
    def __init__(
        self,
        *,
        loader: Callable[[str, str], type] = _import,
        headers: OtlpHeaderParserInterface | None = None,
    ) -> None:
        # The loader is the one seam to the optional packages: tests hand it recorders, and
        # a missing package surfaces as one clear error rather than an ImportError mid-start.
        self._load = loader
        self._headers = headers or OtlpHeaderParser()

    def create(
        self, config: OtlpConfig, environ: Mapping[str, str]
    ) -> OtlpTelemetryExporter | None:
        if not config.enabled:
            return None
        headers = self._headers.parse(environ.get(config.headers_env), source=config.headers_env)
        self._refuse_cleartext(config, headers)
        try:
            return self._build(config, headers)
        except ImportError as exc:
            raise OtlpUnavailableError(
                f"[telemetry.otlp] is enabled but the OpenTelemetry exporter for "
                f"{config.protocol} is not installed ({exc}); "
                "install it with: pip install 'vibey-engine[otlp]'"
            ) from exc

    @staticmethod
    def _refuse_cleartext(config: OtlpConfig, headers: Mapping[str, str]) -> None:
        """Headers are credentials: they do not travel over plain http beyond this machine."""
        if not headers or config.endpoint is None:
            return
        parsed = urlsplit(config.endpoint)
        if parsed.scheme == "http" and parsed.hostname not in _LOOPBACK:
            raise OtlpUnavailableError(
                "[telemetry.otlp] would send request headers over plain http to "
                f"{parsed.hostname}; use an https endpoint, or unset {config.headers_env}"
            )

    def _build(self, config: OtlpConfig, headers: Mapping[str, str]) -> OtlpTelemetryExporter:
        # Imported here, not at module top: these are the optional packages, and so is
        # `otel_export`, which imports the SDK. `bootstrap.py` imports this module on every
        # start, so a base install (no `[otlp]` extra) must never reach the SDK from here.
        from opentelemetry.sdk.metrics.export import PeriodicExportingMetricReader
        from opentelemetry.sdk.trace.export import BatchSpanProcessor

        from vibey.infrastructure.engine.otel_export import OtlpTelemetryExporter

        package = _PACKAGES[config.protocol]
        span_class = self._load(f"{package}.trace_exporter", "OTLPSpanExporter")
        metric_class = self._load(f"{package}.metric_exporter", "OTLPMetricExporter")
        span_exporter = span_class(**self._kwargs(config, headers, "/v1/traces"))
        metric_exporter = metric_class(**self._kwargs(config, headers, "/v1/metrics"))
        timeout_millis = config.timeout_seconds * 1000
        return OtlpTelemetryExporter(
            span_processor=BatchSpanProcessor(span_exporter, export_timeout_millis=timeout_millis),
            metric_reader=PeriodicExportingMetricReader(
                metric_exporter,
                export_interval_millis=config.metric_interval_seconds * 1000,
                export_timeout_millis=timeout_millis,
            ),
            service_name=config.service_name,
        )

    @staticmethod
    def _kwargs(config: OtlpConfig, headers: Mapping[str, str], path: str) -> dict[str, Any]:
        kwargs: dict[str, Any] = {"timeout": config.timeout_seconds}
        if config.endpoint is not None:
            if config.protocol == _HTTP:
                # The HTTP exporter posts to exactly the URL it is given, so the per-signal
                # path is appended here; `endpoint` is the collector's base URL.
                kwargs["endpoint"] = config.endpoint.rstrip("/") + path
            else:
                kwargs["endpoint"] = config.endpoint
                kwargs["insecure"] = urlsplit(config.endpoint).scheme == "http"
        if headers:
            kwargs["headers"] = dict(headers)
        return kwargs
