# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""One message held by the in-memory broker."""

from __future__ import annotations

from dataclasses import dataclass

from vibey.infrastructure.bootstrap.models.amqp_properties import AmqpProperties


@dataclass
class _StoredAmqpMessage:
    body: bytes
    properties: AmqpProperties
    routing_key: str
    count: int = 0  # how many times it was returned to its queue
