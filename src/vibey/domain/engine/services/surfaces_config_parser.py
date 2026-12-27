# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from typing import Any, ClassVar

from vibey.domain.engine.models.config_error import ConfigError
from vibey.domain.engine.models.surface_cache_lane_config import SurfaceCacheLaneConfig
from vibey.domain.engine.models.surfaces_config import SurfacesConfig
from vibey.domain.engine.services.config import Config
from vibey.domain.engine.services.interfaces.surfaces_config_parser_interface import (
    SurfacesConfigParserInterface,
)


class SurfacesConfigParser(SurfacesConfigParserInterface):
    """Validates `[surfaces]` and `[surfaces.cache]` into a `SurfacesConfig`."""

    BOUNDS: ClassVar[dict[str, tuple[int, int | None]]] = {
        "adapter_timeout_seconds": Config.SURFACE_ADAPTER_TIMEOUT_BOUNDS,
        "read_timeout_seconds": (1, 300),
        "write_timeout_seconds": (1, 3600),
        "operation_timeout_seconds": (1, 3600),
        "send_start_by_seconds": (60, 2_592_000),
        "delivery_limit": (1, 100),
        "consumer_timeout_seconds": (60, None),
        "read_prefetch": (1, 1024),
        "read_max_length": (1, None),
        "write_max_length": (1, None),
        "inline_max_bytes": (1024, 15_728_640),
        "reconcile_interval_seconds": (1, None),
        "dead_drain_batch": (1, 10_000),
        "standby_poll_seconds": (1, None),
        "lane_retune_seconds": (1, None),
        "drain_grace_seconds": (0, None),
    }
    CACHE_BOUNDS: ClassVar[dict[str, tuple[int, int | None]]] = {
        "memo_max_entries": (0, 1_000_000),
        "memo_max_value_bytes": (0, None),
    }
    TRANSPORTS: ClassVar[tuple[str, ...]] = ("direct", "queue")

    def parse(self, table: dict[str, Any], path: str) -> SurfacesConfig:
        """Validate one already-parsed table; `path` names it in any error."""
        values: dict[str, Any] = {
            name: self._int(table[name], f"{path}.{name}", bounds)
            for name, bounds in self.BOUNDS.items()
            if name in table
        }
        if "transport" in table:
            values["transport"] = self._transport(table["transport"], f"{path}.transport")
        if "sends_await_outcome" in table:
            values["sends_await_outcome"] = self._bool(
                table["sends_await_outcome"], f"{path}.sends_await_outcome"
            )
        if "retry_backoff_seconds" in table:
            values["retry_backoff_seconds"] = self._backoff(
                table["retry_backoff_seconds"], f"{path}.retry_backoff_seconds"
            )
        if "cache" in table:
            values["cache"] = self._cache(table["cache"], f"{path}.cache")
        config = SurfacesConfig(**values)
        self._check_timeouts(config, path)
        return config

    def _check_timeouts(self, config: SurfacesConfig, path: str) -> None:
        operation = config.operation_timeout_seconds
        if config.adapter_timeout_seconds > operation:
            raise ConfigError(
                f"{path}.adapter_timeout_seconds",
                f"must not exceed operation_timeout_seconds ({operation})",
            )
        backoff = config.retry_backoff_seconds
        minimum = operation * (len(backoff) + 1) + sum(backoff) + 60
        if config.consumer_timeout_seconds < minimum:
            raise ConfigError(
                f"{path}.consumer_timeout_seconds",
                f"must be at least {minimum}: operation_timeout_seconds x (retries + 1) "
                "+ the sum of retry_backoff_seconds + 60",
            )

    @staticmethod
    def _int(value: Any, path: str, bounds: tuple[int, int | None]) -> int:
        low, high = bounds
        allowed = f"from {low} to {high}" if high is not None else f"of at least {low}"
        if (
            isinstance(value, bool)
            or not isinstance(value, int)
            or value < low
            or (high is not None and value > high)
        ):
            raise ConfigError(path, f"must be an integer {allowed}, got {value!r}")
        return value

    @staticmethod
    def _bool(value: Any, path: str) -> bool:
        if not isinstance(value, bool):
            raise ConfigError(path, f"must be true or false, got {value!r}")
        return value

    def _transport(self, value: Any, path: str) -> str:
        if value not in self.TRANSPORTS:
            raise ConfigError(path, f"must be one of {', '.join(self.TRANSPORTS)}, got {value!r}")
        return str(value)

    def _backoff(self, value: Any, path: str) -> tuple[int, ...]:
        if not isinstance(value, list) or len(value) > 10:
            raise ConfigError(path, "must be a list of at most 10 integers")
        return tuple(self._int(item, path, (0, 3600)) for item in value)

    def _cache(self, table: Any, path: str) -> SurfaceCacheLaneConfig:
        if not isinstance(table, dict):
            raise ConfigError(path, "must be a table")
        values: dict[str, Any] = {
            name: self._int(table[name], f"{path}.{name}", bounds)
            for name, bounds in self.CACHE_BOUNDS.items()
            if name in table
        }
        if "memo" in table:
            values["memo"] = self._bool(table["memo"], f"{path}.memo")
        return SurfaceCacheLaneConfig(**values)
