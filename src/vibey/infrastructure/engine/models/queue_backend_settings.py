# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Which queue backend a process uses, and where its broker is."""

from dataclasses import dataclass, field

from vibey.domain.engine.models.queue_rabbit_mq_config import QueueRabbitMqConfig


@dataclass(frozen=True, slots=True)
class QueueBackendSettings:
    backend: str = "postgres"
    amqp_url: str | None = field(default=None, repr=False)  # it can carry a password
    vhost: str = "/"
    prefix: str = "vibey"
    rabbitmq: QueueRabbitMqConfig = field(default_factory=QueueRabbitMqConfig)
