# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Declares `QueueBackendResolver`: which queue backend, and the broker URL to open."""

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.vibey_config import VibeyConfig
    from vibey.infrastructure.engine.models.queue_backend_settings import QueueBackendSettings


@runtime_checkable
class QueueBackendResolverInterface(Protocol):
    def resolve(
        self, config: VibeyConfig | None, environ: Mapping[str, str]
    ) -> QueueBackendSettings:
        """The environment first, then the file, then the defaults."""
        ...

    def connection_url(self, settings: QueueBackendSettings) -> str:
        """The broker URL with the declared vhost, when it names none itself."""
        ...
