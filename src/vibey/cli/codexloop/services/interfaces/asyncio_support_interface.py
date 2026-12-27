# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `AsyncioSupport` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Callable, Coroutine
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.codexloop.contracts.run_result import RunResult


@runtime_checkable
class AsyncioSupportInterface(Protocol):
    @staticmethod
    def sysexit_for(result: RunResult) -> int: ...

    @staticmethod
    def async_command(func: Callable[..., Coroutine[Any, Any, Any]]) -> Callable[..., Any]:
        """Run an async Typer command via ``anyio.run()`` with SIGINT/SIGTERM drain."""
        ...
