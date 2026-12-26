# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `ManagedLock` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Callable
from contextlib import AbstractContextManager
from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class ManagedLockInterface(Protocol):
    @staticmethod
    def lock_for_process(
        receiver: Any,
        msg: Any,
        *,
        max_lock_renewal_seconds: int = ...,
        renewer_factory: Callable[[], Any] | None = None,
    ) -> AbstractContextManager[None]:
        """Register the message with an AutoLockRenewer for the block's duration."""
        ...

    def start(self) -> None: ...

    def close(self) -> None: ...
