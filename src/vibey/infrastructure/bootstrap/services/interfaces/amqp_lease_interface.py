# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""One name, held by one owner."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class AmqpLeaseInterface(Protocol):
    """A lease this process holds. Once lost it is never reclaimed by the same object: the
    holder exits and its supervisor restarts it (ADR-0047 §1)."""

    @property
    def name(self) -> str: ...

    def is_lost(self) -> bool:
        """True once the broker no longer guarantees ownership."""
        ...

    async def wait_lost(self) -> None:
        """Return when the lease is lost."""
        ...

    async def release(self) -> None:
        """Give the lease up; a second call does nothing."""
        ...
