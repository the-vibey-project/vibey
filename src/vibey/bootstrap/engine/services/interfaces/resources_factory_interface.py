# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from contextlib import AbstractAsyncContextManager
from typing import TYPE_CHECKING, Protocol, runtime_checkable

from vibey.application.engine.services.interfaces.notification_sink_interface import (
    NotificationSinkInterface,
)
from vibey.application.engine.services.interfaces.repository_telemetry_interface import (
    RepositoryTelemetryInterface,
)
from vibey.bootstrap.engine.services.interfaces.persistence_interface import PersistenceInterface

if TYPE_CHECKING:
    from vibey.domain.engine.models.reap_thresholds import ReapThresholds


@runtime_checkable
class ResourcesFactoryInterface(Protocol):
    """Opens the persistence behind one app, and closes it on exit."""

    def open(
        self,
        url: str | None,
        *,
        notifications: NotificationSinkInterface,
        telemetry: RepositoryTelemetryInterface,
        reap_thresholds: ReapThresholds,
    ) -> AbstractAsyncContextManager[PersistenceInterface]: ...
