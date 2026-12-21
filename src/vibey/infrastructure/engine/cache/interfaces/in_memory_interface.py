# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The in-memory cache seam.

Mirrors `vibey/infrastructure/cache/in_memory.py` (ADR-0016). Interfaces
declare; they never consume.
"""

from typing import Protocol, runtime_checkable

from vibey.application.engine.interfaces.cache import CachePort


@runtime_checkable
class InMemoryCacheInterface(CachePort, Protocol):
    """The in-memory implementation of the Cache port."""
