# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import Protocol, runtime_checkable

from vibey.application.engine.services.interfaces.queue_reap_store_interface import (
    QueueReapStoreInterface,
)


@runtime_checkable
class PostgresQueueReapStoreInterface(QueueReapStoreInterface, Protocol):
    """Reaps leases, measures ready work and parks dead letters, each write in one
    transaction with its ledger event."""
