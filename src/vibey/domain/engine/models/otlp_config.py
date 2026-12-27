# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import re
from dataclasses import dataclass
from urllib.parse import urlsplit

from vibey.domain.engine.models.config_error import ConfigError
from vibey.domain.engine.services.config import Config


@dataclass(frozen=True, slots=True)
class OtlpConfig:
    """`[telemetry.otlp]`: the OpenTelemetry (OTLP) exporter, off unless `enabled`.

    No key holds a secret. Request headers (usually a bearer token) are read from the
    environment variable named by `headers_env`, as `k=v,k2=v2`; the file only ever names
    that variable. The endpoint may not carry userinfo for the same reason.
    """

    enabled: bool = False
    # None leaves the endpoint to the SDK's own rules (`OTEL_EXPORTER_OTLP_ENDPOINT`, else
    # the protocol's localhost default).
    endpoint: str | None = None
    protocol: str = "http/protobuf"
    headers_env: str = Config.DEFAULT_OTLP_HEADERS_ENV
    service_name: str = Config.DEFAULT_OTLP_SERVICE_NAME
    metric_interval_seconds: int = Config.DEFAULT_OTLP_METRIC_INTERVAL_SECONDS
    timeout_seconds: int = Config.DEFAULT_OTLP_TIMEOUT_SECONDS

    def __post_init__(self) -> None:
        if self.protocol not in Config.OTLP_PROTOCOLS:
            raise ConfigError(
                "telemetry.otlp.protocol", f"must be one of {', '.join(Config.OTLP_PROTOCOLS)}"
            )
        if self.endpoint is not None:
            parsed = urlsplit(self.endpoint)
            if parsed.scheme not in ("http", "https") or not parsed.hostname:
                raise ConfigError("telemetry.otlp.endpoint", "must be an http(s) URL")
            if parsed.username is not None or parsed.password is not None:
                raise ConfigError(
                    "telemetry.otlp.endpoint",
                    "must not carry credentials; put request headers in the environment "
                    "variable named by headers_env",
                )
        # Only an OpenTelemetry headers variable may be named: the file chooses where the
        # headers go, so it must not also be able to choose any secret in the environment to
        # send there (`GITHUB_TOKEN`, a DSN).
        if not re.fullmatch(r"OTEL_[A-Z0-9_]*HEADERS", self.headers_env):
            raise ConfigError(
                "telemetry.otlp.headers_env",
                "must be an OpenTelemetry headers variable, such as OTEL_EXPORTER_OTLP_HEADERS",
            )
        if not self.service_name.strip():
            raise ConfigError("telemetry.otlp.service_name", "must not be empty")
        for name in ("metric_interval_seconds", "timeout_seconds"):
            if getattr(self, name) < 1:
                raise ConfigError(f"telemetry.otlp.{name}", "must be at least 1")
