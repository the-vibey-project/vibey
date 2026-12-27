# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Declares `RabbitMqQueueComposition`: the broker queue over an opened database."""

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.bootstrap.engine.models.rabbit_mq_queue import RabbitMqQueue
    from vibey.bootstrap.engine.services.interfaces.persistence_interface import (
        PersistenceInterface,
    )
    from vibey.application.engine.services.interfaces.repository_telemetry_interface import (
        RepositoryTelemetryInterface,
    )


@runtime_checkable
class RabbitMqQueueCompositionInterface(Protocol):
    def compose(
        self, store: "PersistenceInterface", telemetry: "RepositoryTelemetryInterface"
    ) -> "RabbitMqQueue": ...
