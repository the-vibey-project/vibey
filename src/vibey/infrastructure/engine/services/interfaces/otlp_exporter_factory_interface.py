# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from vibey.domain.engine.models.otlp_config import OtlpConfig
    from vibey.infrastructure.engine.services.interfaces.telemetry_exporter_interface import (
        TelemetryExporterInterface,
    )


class OtlpExporterFactoryInterface(Protocol):
    """`[telemetry.otlp]` to a live exporter, or None when it is off."""

    def create(
        self, config: OtlpConfig, environ: Mapping[str, str]
    ) -> TelemetryExporterInterface | None: ...
