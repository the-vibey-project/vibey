# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The Redis cache seam.

Mirrors `vibey/infrastructure/cache/redis.py` (ADR-0016). Interfaces declare;
they never consume.
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from vibey.application.engine.services.interfaces.cache_port_interface import CachePortInterface


@runtime_checkable
class RedisCacheAdapterInterface(CachePortInterface, Protocol):
    """The self-hosted Redis implementation of the Cache port."""

    async def server_version(self) -> str:
        """What the server says it is: `valkey_version`, else `redis_version`."""
        ...
