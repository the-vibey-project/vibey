# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The cache port, queued."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from vibey.application.engine.services.interfaces.cache_port_interface import (
    CachePortInterface,
)


@runtime_checkable
class QueuedCacheInterface(CachePortInterface, Protocol):
    """The port, carried by the surface's lane."""
