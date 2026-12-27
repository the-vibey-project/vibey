# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Declares `DispatchRelay`: the drain of `job_outbox` into the broker.

The dispatch is typed `Any`: an interface imports nothing outside `models/` or `contracts/`.
"""

from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class DispatchRelayInterface(Protocol):
    async def publish(self, dispatch: Any) -> None: ...

    async def drain(self, limit: int | None = None) -> int: ...

    async def flush_soon(self) -> None: ...
