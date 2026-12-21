# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`[telemetry.otlp]`: the OTLP exporter's declared keys. Off by default, and no key carries
a secret -- headers come from a named environment variable, never from the file."""

from __future__ import annotations

import pytest

from vibey.domain.engine.models.config_error import ConfigError
from vibey.domain.engine.models.otlp_config import OtlpConfig
from vibey.domain.engine.services.config import Config

_PROJECT = '[project]\nname = "x"\n\n'


def test_the_exporter_is_off_by_default() -> None:
    config = Config.load_config_from_string(_PROJECT)
    otlp = config.telemetry.otlp
    assert otlp == OtlpConfig()
    assert otlp.enabled is False
    assert otlp.endpoint is None
    assert otlp.protocol == "http/protobuf"
    assert otlp.headers_env == "OTEL_EXPORTER_OTLP_HEADERS"
    assert otlp.service_name == "vibey"
    assert otlp.metric_interval_seconds == 60
    assert otlp.timeout_seconds == 10


def test_every_key_loads_from_toml() -> None:
    config = Config.load_config_from_string(
        _PROJECT + "[telemetry.otlp]\n"
        "enabled = true\n"
        'endpoint = "https://collector.example:4318"\n'
        'protocol = "grpc"\n'
        'headers_env = "OTEL_MY_HEADERS"\n'
        'service_name = "vibey-worker"\n'
        "metric_interval_seconds = 15\n"
        "timeout_seconds = 3\n"
    )
    otlp = config.telemetry.otlp
    assert otlp.enabled is True
    assert otlp.endpoint == "https://collector.example:4318"
    assert otlp.protocol == "grpc"
    assert otlp.headers_env == "OTEL_MY_HEADERS"
    assert otlp.service_name == "vibey-worker"
    assert otlp.metric_interval_seconds == 15
    assert otlp.timeout_seconds == 3


@pytest.mark.parametrize(
    ("fragment", "path"),
    [
        ('protocol = "carrier-pigeon"', "telemetry.otlp.protocol"),
        ('endpoint = "collector.example:4318"', "telemetry.otlp.endpoint"),
        ('endpoint = "https://user:hunter2@collector.example"', "telemetry.otlp.endpoint"),
        ("endpoint = 4318", "telemetry.otlp.endpoint"),
        ("enabled = 1", "telemetry.otlp"),
        ('headers_env = "NOT A NAME"', "telemetry.otlp.headers_env"),
        ('headers_env = "GITHUB_TOKEN"', "telemetry.otlp.headers_env"),
        ('headers_env = "VIBEY_PG_URL"', "telemetry.otlp.headers_env"),
        ('headers_env = ""', "telemetry.otlp.headers_env"),
        ("headers_env = 7", "telemetry.otlp.headers_env"),
        ('service_name = ""', "telemetry.otlp.service_name"),
        ("service_name = 7", "telemetry.otlp.service_name"),
        ("metric_interval_seconds = 0", "telemetry.otlp.metric_interval_seconds"),
        ("timeout_seconds = 0", "telemetry.otlp.timeout_seconds"),
        ("timeout_seconds = true", "telemetry.otlp.timeout_seconds"),
    ],
)
def test_a_bad_key_is_refused_naming_it(fragment: str, path: str) -> None:
    with pytest.raises(ConfigError) as error:
        Config.load_config_from_string(_PROJECT + f"[telemetry.otlp]\n{fragment}\n")
    assert path in str(error.value)


def test_a_literal_headers_table_is_refused() -> None:
    # A header is usually a bearer token. The file never holds one (doctrine: no secrets in
    # config); the headers come from the environment variable named by `headers_env`.
    with pytest.raises(ConfigError) as error:
        Config.load_config_from_string(
            _PROJECT + '[telemetry.otlp]\nheaders = "authorization=Bearer abc"\n'
        )
    assert "telemetry.otlp.headers" in str(error.value)


def test_a_non_table_otlp_is_refused() -> None:
    with pytest.raises(ConfigError):
        Config.load_config_from_string(_PROJECT + "[telemetry]\notlp = true\n")
