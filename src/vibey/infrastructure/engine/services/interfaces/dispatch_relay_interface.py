# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Declares `DispatchRelay`: the drain of `job_outbox` into the broker."""

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.services.job_dispatch import JobDispatch


@runtime_checkable
class DispatchRelayInterface(Protocol):
    async def publish(self, dispatch: "JobDispatch") -> None: ...

    async def drain(self, limit: int | None = None) -> int: ...

    async def flush_soon(self) -> None: ...
