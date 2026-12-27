# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Declares `PostgresQueueConsumerControl`: the database queue's consumer control."""

from typing import Protocol, runtime_checkable

from vibey.application.engine.services.interfaces.queue_consumer_control_interface import (
    QueueConsumerControlInterface,
)


@runtime_checkable
class PostgresQueueConsumerControlInterface(QueueConsumerControlInterface, Protocol):
    """Adds nothing to the port."""
