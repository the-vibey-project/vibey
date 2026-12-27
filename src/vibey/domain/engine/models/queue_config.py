# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass, field
from typing import Any

from vibey.domain.engine.models.config_error import ConfigError
from vibey.domain.engine.models.queue_defect_config import QueueDefectConfig
from vibey.domain.engine.models.queue_priority_config import QueuePriorityConfig
from vibey.domain.engine.models.queue_rabbit_mq_config import QueueRabbitMqConfig
from vibey.domain.engine.services.queue_reap_config import QueueReapConfig


@dataclass(frozen=True, slots=True)
class QueueConfig:
    """`[queue]`: the job queue's declared policy."""

    priority: QueuePriorityConfig = field(default_factory=QueuePriorityConfig)
    reap: QueueReapConfig = field(default_factory=QueueReapConfig)
    defect: QueueDefectConfig = field(default_factory=QueueDefectConfig)
    backend: str = "postgres"
    """`postgres` (today) or `rabbitmq`; read by the queue port's selection (ADR-0044 §1)."""
    rabbitmq: QueueRabbitMqConfig = field(default_factory=QueueRabbitMqConfig)

    def __post_init__(self) -> None:
        from vibey.domain.engine.services.config import Config

        if self.backend not in Config.QUEUE_BACKENDS:
            raise ConfigError(
                "queue.backend", f"must be one of {Config.QUEUE_BACKENDS}, got {self.backend!r}"
            )

    @classmethod
    def from_data(cls, data: dict[str, Any]) -> "QueueConfig":
        """Read `[queue]` from a whole parsed document. Needs nothing else in it, so a
        reader that wants only the queue policy does not demand `[project]`."""
        from vibey.domain.engine.services.config import Config

        table = Config._optional(data, "queue", "queue", dict, {})
        priority = Config._optional(table, "priority", "queue.priority", dict, {})
        reap = Config._optional(table, "reap", "queue.reap", dict, {})
        defect = Config._optional(table, "defect", "queue.defect", dict, {})
        rabbitmq = Config._optional(table, "rabbitmq", "queue.rabbitmq", dict, {})
        return cls(
            priority=QueuePriorityConfig.from_table(priority, "queue.priority"),
            reap=QueueReapConfig.from_table(reap, "queue.reap"),
            defect=QueueDefectConfig.from_table(defect, "queue.defect"),
            backend=Config._optional(table, "backend", "queue.backend", str, "postgres"),
            rabbitmq=QueueRabbitMqConfig.from_table(rabbitmq, "queue.rabbitmq"),
        )
