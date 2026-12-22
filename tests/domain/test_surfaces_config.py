# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`[surfaces]` and `[surfaces.cache]` (#911)."""

from typing import Any

import pytest

from vibey.domain.engine.models.config_error import ConfigError
from vibey.domain.engine.models.surface_cache_lane_config import SurfaceCacheLaneConfig
from vibey.domain.engine.models.surfaces_config import SurfacesConfig
from vibey.domain.engine.services.config import Config


def _surfaces(table: dict[str, Any]) -> SurfacesConfig:
    return Config.parse_config({"project": {"name": "x"}, "surfaces": table}).surfaces


def _refusal(table: dict[str, Any]) -> ConfigError:
    with pytest.raises(ConfigError) as error:
        _surfaces(table)
    return error.value


def test_defaults_match_the_adr_table() -> None:
    config = Config.parse_config({"project": {"name": "x"}}).surfaces

    assert config == SurfacesConfig()
    assert (
        config.transport,
        config.adapter_timeout_seconds,
        config.read_timeout_seconds,
        config.write_timeout_seconds,
        config.operation_timeout_seconds,
        config.send_start_by_seconds,
        config.sends_await_outcome,
        config.delivery_limit,
        config.consumer_timeout_seconds,
        config.retry_backoff_seconds,
    ) == ("direct", 10, 5, 30, 60, 86_400, False, 5, 900, (1, 5, 30))
    assert (
        config.read_prefetch,
        config.read_max_length,
        config.write_max_length,
        config.inline_max_bytes,
        config.reconcile_interval_seconds,
        config.dead_drain_batch,
        config.standby_poll_seconds,
        config.drain_grace_seconds,
    ) == (64, 10_000, 100_000, 8_388_608, 30, 100, 5, 30)
    assert config.cache == SurfaceCacheLaneConfig(True, 10_000, 65_536)


def test_every_key_is_read_from_the_file() -> None:
    config = _surfaces(
        {
            "transport": "queue",
            "sends_await_outcome": True,
            "retry_backoff_seconds": [],
            "drain_grace_seconds": 0,
            "cache": {"memo": False, "memo_max_entries": 0, "memo_max_value_bytes": 0},
        }
    )

    assert config.transport == "queue"
    assert config.sends_await_outcome is True
    assert config.retry_backoff_seconds == ()
    assert config.drain_grace_seconds == 0
    assert config.cache == SurfaceCacheLaneConfig(False, 0, 0)


@pytest.mark.parametrize(
    ("key", "bad"),
    [
        ("adapter_timeout_seconds", 0),
        ("adapter_timeout_seconds", 601),
        ("read_timeout_seconds", 0),
        ("read_timeout_seconds", 301),
        ("write_timeout_seconds", 3601),
        ("operation_timeout_seconds", 0),
        ("send_start_by_seconds", 59),
        ("send_start_by_seconds", 2_592_001),
        ("sends_await_outcome", 1),
        ("delivery_limit", 101),
        ("consumer_timeout_seconds", 59),
        ("read_prefetch", 1025),
        ("read_max_length", 0),
        ("write_max_length", 0),
        ("inline_max_bytes", 1023),
        ("inline_max_bytes", 15_728_641),
        ("reconcile_interval_seconds", 0),
        ("dead_drain_batch", 10_001),
        ("standby_poll_seconds", 0),
        ("drain_grace_seconds", -1),
        ("cache.memo", "yes"),
        ("cache.memo_max_entries", 1_000_001),
        ("cache.memo_max_value_bytes", -1),
    ],
)
def test_each_key_is_bounded(key: str, bad: object) -> None:
    *table, name = key.split(".")
    error = _refusal({"cache": {name: bad}} if table else {name: bad})

    assert error.path == f"surfaces.{key}"


@pytest.mark.parametrize("key", ["adapter_timeout_seconds", "read_prefetch", "delivery_limit"])
def test_ints_refuse_booleans(key: str) -> None:
    assert _refusal({key: True}).path == f"surfaces.{key}"


def test_the_cache_must_be_a_table() -> None:
    with pytest.raises(ConfigError, match="cache"):
        _surfaces({"cache": 1})


def test_adapter_timeout_cannot_exceed_the_operation_timeout() -> None:
    error = _refusal({"adapter_timeout_seconds": 90, "operation_timeout_seconds": 60})

    assert error.path == "surfaces.adapter_timeout_seconds"
    assert "operation_timeout_seconds" in error.message
    assert _refusal({"operation_timeout_seconds": 5}).path == "surfaces.adapter_timeout_seconds"
    assert _surfaces({"adapter_timeout_seconds": 60}).adapter_timeout_seconds == 60


def test_consumer_timeout_covers_every_retry() -> None:
    backoff = [1, 5, 30, 60]

    error = _refusal({"retry_backoff_seconds": backoff, "consumer_timeout_seconds": 300})

    assert error.path == "surfaces.consumer_timeout_seconds"
    assert "456" in error.message
    config = _surfaces({"retry_backoff_seconds": backoff, "consumer_timeout_seconds": 456})
    assert config.consumer_timeout_seconds == 456


@pytest.mark.parametrize("bad", [5, [1] * 11, [-1], [3601], [True], ["1"]])
def test_backoff_is_a_short_list_of_bounded_ints(bad: object) -> None:
    assert _refusal({"retry_backoff_seconds": bad}).path == "surfaces.retry_backoff_seconds"


@pytest.mark.parametrize("bad", ["amqp", 1])
def test_transport_is_direct_or_queue(bad: object) -> None:
    assert _refusal({"transport": bad}).path == "surfaces.transport"


def test_a_cache_table_keeps_the_defaults_it_does_not_name() -> None:
    assert _surfaces({"cache": {"memo_max_entries": 1}}).cache == SurfaceCacheLaneConfig(True, 1)
