# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The persistent, pipelining Valkey client behind the Cache port."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol, runtime_checkable

from vibey.application.engine.services.interfaces.cache_port_interface import CachePortInterface


@runtime_checkable
class PipelinedRedisCacheInterface(CachePortInterface, Protocol):
    async def get_many_with_ttl(self, keys: Sequence[str]) -> list[tuple[str | None, int]]:
        """`(value, PTTL in ms)` per key in order: -2 when absent, -1 when it never expires."""
        ...

    async def close(self) -> None:
        """Close the connection if one is open; the next call opens another."""
        ...
