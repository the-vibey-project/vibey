# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class BusConfig:
    """`[bus]`: the service-bus surface (sovereign default: RabbitMQ)."""

    url: str | None = None
    username: str | None = None
    password: str | None = None
    vhost: str = "/"
    mode: str = "auto"
    hybrid_concurrency: int = 4
    """The vhost vibey's queues, and the reaper's reads, are scoped to (ADR-0056)."""
    amqp_url: str | None = None
    """The AMQP endpoint, as distinct from `url` (the management HTTP API). Empty means the
    in-cluster RabbitMQ (ADR-0044 §1)."""
    prefix: str = "vibey"
    """Prefixes every exchange and queue vibey declares, so they stay apart from another
    application's (Plane's Celery) on a shared broker (12.c, ADR-0044 §7)."""
