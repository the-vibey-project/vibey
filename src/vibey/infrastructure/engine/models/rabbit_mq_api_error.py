# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The RabbitMQ management HTTP API, spoken with stdlib urllib only (ADR-0042).

One client for everything vibey says to the management plugin: the bus adapter's
declare, publish and get, and the reaper's measurements and policy (ADR-0056). No AMQP
client is involved; the management API is a diagnostics surface, which is why the bus
adapter over it is at-most-once and why the job queue's transport (ADR-0044) is not it.
"""

from __future__ import annotations


class RabbitMqApiError(RuntimeError):
    """The management API answered with an HTTP error. `status` is its code."""

    def __init__(self, status: int, reason: str) -> None:
        super().__init__(f"RabbitMQ API error {status}: {reason}")
        self.status = status
