# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Which queue backend a process uses, and where its broker is."""

from collections.abc import Mapping
from dataclasses import dataclass, field
from urllib.parse import quote, urlsplit, urlunsplit

from vibey.domain.engine.models.config_error import ConfigError
from vibey.domain.engine.models.queue_rabbit_mq_config import QueueRabbitMqConfig
from vibey.domain.engine.models.vibey_config import VibeyConfig
from vibey.domain.engine.services.config import Config


@dataclass(frozen=True, slots=True)
class QueueBackendSettings:
    backend: str = "postgres"
    amqp_url: str | None = field(default=None, repr=False)  # it can carry a password
    vhost: str = "/"
    prefix: str = "vibey"
    rabbitmq: QueueRabbitMqConfig = field(default_factory=QueueRabbitMqConfig)

    @classmethod
    def from_sources(
        cls, config: VibeyConfig | None, environ: Mapping[str, str]
    ) -> "QueueBackendSettings":
        """The environment first (an empty value counts as unset), then `[queue]` and
        `[bus]`, then the defaults."""
        base = cls()
        if config is not None:
            base = cls(
                backend=config.queue.backend,
                amqp_url=config.bus.amqp_url,
                vhost=config.bus.vhost,
                prefix=config.bus.prefix,
                rabbitmq=config.queue.rabbitmq,
            )
        backend = environ.get("VIBEY_QUEUE_BACKEND") or base.backend
        if backend not in Config.QUEUE_BACKENDS:
            raise ConfigError(
                "VIBEY_QUEUE_BACKEND",
                f"must be one of {Config.QUEUE_BACKENDS}, got {backend!r}",
            )
        return cls(
            backend=backend,
            amqp_url=environ.get("VIBEY_BUS_AMQP_URL") or base.amqp_url,
            vhost=environ.get("VIBEY_BUS_VHOST") or base.vhost,
            prefix=environ.get("VIBEY_BUS_PREFIX") or base.prefix,
            rabbitmq=base.rabbitmq,
        )

    def connection_url(self) -> str:
        """The URL with the declared vhost, when the URL names none itself."""
        parts = urlsplit(self.amqp_url or "")
        if parts.path.strip("/") or self.vhost == "/":
            return self.amqp_url or ""
        return urlunsplit(parts._replace(path="/" + quote(self.vhost, safe="")))
