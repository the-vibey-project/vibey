# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass
from typing import Any, ClassVar

from vibey.domain.engine.models.config_error import ConfigError
from vibey.domain.engine.models.reap_thresholds import ReapThresholds
from vibey.domain.engine.services.broker_policy import BrokerPolicy
from vibey.domain.engine.services.interfaces.queue_reap_config_interface import (
    QueueReapConfigInterface,
)
from vibey.domain.engine.services.queue_reap import QueueReap


@dataclass(frozen=True, slots=True)
class QueueReapConfig(QueueReapConfigInterface):
    """`[queue.reap]`: when queued or held work counts as stuck, and what bounds it
    (ADR-0056). Every threshold is a key (12.c); the defaults are measured choices, each
    explained in docs/reference/configuration.md.

    The same thresholds judge the PostgreSQL job queue and every queue on the broker, so
    both reap identically. The broker keys (`owned_queue_pattern`, `consumer_timeout_seconds`,
    `delivery_limit`, ...) become the policy vibey reconciles onto the queues it owns.
    """

    enabled: bool = True
    interval_seconds: int = 60
    lease_grace_seconds: int = QueueReap.DEFAULT_LEASE_GRACE_SECONDS
    stale_ready_seconds: int = QueueReap.DEFAULT_STALE_READY_SECONDS
    dead_letter_min_depth: int = QueueReap.DEFAULT_DEAD_LETTER_MIN_DEPTH
    dead_letter_peek_limit: int = 100
    owned_queue_pattern: str = r"^vibey\."
    dead_letter_queue_pattern: str = r"(\.dlq|\.dead)$"
    policy_name: str = "vibey-reap"
    policy_priority: int = 0
    consumer_timeout_seconds: int = 21600
    """Six hours: at least the longest job lease (two hours for BUILD) with room, the
    ADR-0044 default. Applies to vibey's own queues only; the broker-wide default is the
    chart's `surfaces.rabbitmq.consumerTimeoutMs`."""
    delivery_limit: int = 20

    _POSITIVE: ClassVar[tuple[str, ...]] = (
        "interval_seconds",
        "stale_ready_seconds",
        "dead_letter_min_depth",
        "dead_letter_peek_limit",
        "consumer_timeout_seconds",
        "delivery_limit",
    )

    MAX_LEASE_GRACE_SECONDS: ClassVar[int] = 86_400
    """A day. A grace longer than that leaves a dead worker's job held for longer than any
    lease vibey writes is meant to last, which is no longer a grace."""

    MAX_DEAD_LETTER_PEEK_LIMIT: ClassVar[int] = 1_000
    """One management-API read returns every message it asks for in one response."""

    MIN_CONSUMER_TIMEOUT_SECONDS: ClassVar[int] = 7_200
    """The longest job lease vibey writes (BUILD, two hours). Below it, the broker would
    close the channel of a healthy consumer still inside its lease."""

    def __post_init__(self) -> None:
        for name in self._POSITIVE:
            if getattr(self, name) < 1:
                raise ConfigError(f"queue.reap.{name}", "must be at least 1")
        if not 0 <= self.lease_grace_seconds <= self.MAX_LEASE_GRACE_SECONDS:
            raise ConfigError(
                "queue.reap.lease_grace_seconds",
                f"must be from 0 to {self.MAX_LEASE_GRACE_SECONDS}",
            )
        if self.dead_letter_peek_limit > self.MAX_DEAD_LETTER_PEEK_LIMIT:
            raise ConfigError(
                "queue.reap.dead_letter_peek_limit",
                f"must be at most {self.MAX_DEAD_LETTER_PEEK_LIMIT}",
            )
        if self.consumer_timeout_seconds < self.MIN_CONSUMER_TIMEOUT_SECONDS:
            raise ConfigError(
                "queue.reap.consumer_timeout_seconds",
                f"must be at least {self.MIN_CONSUMER_TIMEOUT_SECONDS}, the longest job lease",
            )
        if self.policy_priority < 0:
            raise ConfigError("queue.reap.policy_priority", "must not be negative")
        try:
            self.broker_policy()
        except ValueError as exc:
            raise ConfigError("queue.reap", str(exc)) from exc

    @classmethod
    def from_table(cls, table: dict[str, Any], path: str) -> "QueueReapConfig":
        """Validate one already-parsed table; `path` names it in any error."""
        values: dict[str, Any] = {}
        for key in cls.__dataclass_fields__:
            if key not in table:
                continue
            default = getattr(cls(), key)
            value = table[key]
            # bool is an int to isinstance; a threshold written `true` is a mistake.
            if type(value) is not type(default):
                raise ConfigError(
                    f"{path}.{key}",
                    f"must be a {type(default).__name__}, got {type(value).__name__}",
                )
            values[key] = value
        unknown = sorted(set(table) - set(cls.__dataclass_fields__))
        if unknown:
            raise ConfigError(f"{path}.{unknown[0]}", "is not a [queue.reap] key")
        return cls(**values)

    def thresholds(self) -> ReapThresholds:
        return ReapThresholds(
            lease_grace_seconds=self.lease_grace_seconds,
            stale_ready_seconds=self.stale_ready_seconds,
            dead_letter_min_depth=self.dead_letter_min_depth,
        )

    def broker_policy(self) -> BrokerPolicy:
        return BrokerPolicy(
            name=self.policy_name,
            pattern=self.owned_queue_pattern,
            consumer_timeout_ms=self.consumer_timeout_seconds * 1000,
            delivery_limit=self.delivery_limit,
            priority=self.policy_priority,
            dead_letter_pattern=self.dead_letter_queue_pattern,
        )
