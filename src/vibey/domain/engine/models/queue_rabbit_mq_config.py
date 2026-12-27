# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass
from typing import Any, ClassVar

from vibey.domain.engine.models.config_error import ConfigError


@dataclass(frozen=True, slots=True)
class QueueRabbitMqConfig:
    """`[queue.rabbitmq]`: how the RabbitMQ job queue paces itself (ADR-0044).

    Declared and validated only; nothing reads it until the RabbitMQ backend lands. Every
    number a downstream lane would otherwise hard-code is a key (12.c).
    """

    delivery_limit: int = 20
    consumer_timeout_seconds: int = 21600
    wait_tiers_seconds: tuple[int, ...] = (1, 5, 30, 120, 600, 3600)
    reconcile_interval_seconds: int = 30
    """0 means every call."""
    redispatch_after_seconds: int = 900
    first_claim_wait_seconds: float = 2.0
    relay_reclaim_seconds: int = 60
    """A relay's `sending` row older than this is reclaimed."""
    relay_batch: int = 100
    """Rows one relay drain publishes."""
    relay_flush_batch: int = 20
    """Rows the after-commit fast path publishes."""
    sweep_batch: int = 500
    """Rows one lost-dispatch sweep examines."""
    dead_drain_batch: int = 100
    """Dead pointers one reconcile parks."""

    # name -> (lowest allowed, highest allowed or None for no ceiling)
    _BOUNDS: ClassVar[dict[str, tuple[float, float | None]]] = {
        "delivery_limit": (1, 1000),
        "consumer_timeout_seconds": (60, None),
        "reconcile_interval_seconds": (0, None),
        "redispatch_after_seconds": (60, None),
        "first_claim_wait_seconds": (0, None),
        "relay_reclaim_seconds": (1, None),
        "relay_batch": (1, 10_000),
        "relay_flush_batch": (1, 10_000),
        "sweep_batch": (1, 100_000),
        "dead_drain_batch": (1, 10_000),
    }

    def __post_init__(self) -> None:
        for name, (low, high) in self._BOUNDS.items():
            value = getattr(self, name)
            if value < low or (high is not None and value > high):
                span = f"at least {low}" if high is None else f"from {low} to {high}"
                raise ConfigError(f"queue.rabbitmq.{name}", f"must be {span}")
        path = "queue.rabbitmq.wait_tiers_seconds"
        tiers = self.wait_tiers_seconds
        if not tiers:
            raise ConfigError(path, "must not be empty")
        if any(tier < 1 for tier in tiers):
            raise ConfigError(path, "every tier must be at least 1 second")
        if any(later <= earlier for earlier, later in zip(tiers, tiers[1:], strict=False)):
            raise ConfigError(path, "must be strictly ascending")

    @classmethod
    def from_table(cls, table: dict[str, Any], path: str) -> "QueueRabbitMqConfig":
        unknown = sorted(set(table) - set(cls.__dataclass_fields__))
        if unknown:
            raise ConfigError(f"{path}.{unknown[0]}", "is not a [queue.rabbitmq] key")
        values: dict[str, Any] = {}
        for key, value in table.items():
            where = f"{path}.{key}"
            if key == "wait_tiers_seconds":
                # bool is an int to isinstance; a tier written `true` is a mistake.
                if not isinstance(value, list) or any(type(tier) is not int for tier in value):
                    raise ConfigError(where, "must be a list of integers")
                values[key] = tuple(value)
            elif key == "first_claim_wait_seconds":
                if type(value) not in (int, float):
                    raise ConfigError(where, f"must be a number, got {type(value).__name__}")
                values[key] = float(value)
            else:
                if type(value) is not int:
                    raise ConfigError(where, f"must be a int, got {type(value).__name__}")
                values[key] = value
        return cls(**values)
