# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass, field

from vibey.domain.engine.models.config_error import ConfigError
from vibey.domain.engine.models.otlp_config import OtlpConfig
from vibey.domain.engine.services.config import Config


@dataclass(frozen=True, slots=True)
class TelemetryConfig:
    """Whether in-process spans and production rotation metrics are recorded, and whether
    they are also exported over OTLP (`otlp`, off by default)."""

    enabled: bool = True
    export_path: str | None = None
    otlp: OtlpConfig = field(default_factory=OtlpConfig)
    # Newest-N caps on the in-process buffers, so a long-running worker cannot grow them
    # without bound. Both must be at least 1.
    max_spans: int = Config.DEFAULT_TELEMETRY_MAX_SPANS
    max_samples: int = Config.DEFAULT_TELEMETRY_MAX_SAMPLES

    def __post_init__(self) -> None:
        for name in ("max_spans", "max_samples"):
            if getattr(self, name) < 1:
                raise ConfigError(f"telemetry.{name}", "must be at least 1")
