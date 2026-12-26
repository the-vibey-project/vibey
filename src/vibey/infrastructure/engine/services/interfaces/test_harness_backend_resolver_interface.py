# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `TestHarnessBackendResolver` offers."""

from collections.abc import Awaitable, Callable
from typing import Protocol, runtime_checkable


@runtime_checkable
class TestHarnessBackendResolverInterface(Protocol):
    async def resolve(
        self, *, backend: str, amqp_url: str | None, probe: Callable[[], Awaitable[str | None]]
    ) -> tuple[str, str | None]: ...
