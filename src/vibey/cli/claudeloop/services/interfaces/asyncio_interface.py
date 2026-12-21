# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Asyncio` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class AsyncioInterface(Protocol):
    @staticmethod
    def async_command(func: Callable[..., Awaitable[Any]]) -> Callable[..., Any]:
        """Wrap an async Typer command body so Typer (sync) can call it directly."""
        ...
