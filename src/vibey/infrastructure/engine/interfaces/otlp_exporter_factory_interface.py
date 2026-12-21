# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The seam of `infrastructure/otlp_exporter_factory.py` (ADR-0016). Interfaces declare; they
never consume."""

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from vibey.domain.engine.config import OtlpConfig
    from vibey.infrastructure.engine.interfaces.otel_interface import TelemetryExporterInterface


class OtlpHeaderParserInterface(Protocol):
    """`k=v,k2=v2` (the OpenTelemetry environment-variable form) to a header mapping."""

    def parse(self, raw: str | None, *, source: str) -> dict[str, str]: ...


class OtlpExporterFactoryInterface(Protocol):
    """`[telemetry.otlp]` to a live exporter, or None when it is off."""

    def create(
        self, config: OtlpConfig, environ: Mapping[str, str]
    ) -> TelemetryExporterInterface | None: ...
