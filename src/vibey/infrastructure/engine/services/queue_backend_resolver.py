# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Resolves the queue backend from the environment and `vibey.toml`."""

from collections.abc import Mapping
from urllib.parse import quote, urlsplit, urlunsplit

from vibey.domain.engine.models.config_error import ConfigError
from vibey.domain.engine.models.vibey_config import VibeyConfig
from vibey.domain.engine.services.config import Config
from vibey.infrastructure.engine.models.queue_backend_settings import QueueBackendSettings
from vibey.infrastructure.engine.services.interfaces.queue_backend_resolver_interface import (
    QueueBackendResolverInterface,
)


class QueueBackendResolver(QueueBackendResolverInterface):
    def resolve(
        self, config: VibeyConfig | None, environ: Mapping[str, str]
    ) -> QueueBackendSettings:
        """The environment first (an empty value counts as unset), then `[queue]` and
        `[bus]`, then the defaults."""
        base = QueueBackendSettings()
        if config is not None:
            base = QueueBackendSettings(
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
        return QueueBackendSettings(
            backend=backend,
            amqp_url=environ.get("VIBEY_BUS_AMQP_URL") or base.amqp_url,
            vhost=environ.get("VIBEY_BUS_VHOST") or base.vhost,
            prefix=environ.get("VIBEY_BUS_PREFIX") or base.prefix,
            rabbitmq=base.rabbitmq,
        )

    def connection_url(self, settings: QueueBackendSettings) -> str:
        """The URL with the declared vhost, when the URL names none itself."""
        parts = urlsplit(settings.amqp_url or "")
        if parts.path.strip("/") or settings.vhost == "/":
            return settings.amqp_url or ""
        return urlunsplit(parts._replace(path="/" + quote(settings.vhost, safe="")))
