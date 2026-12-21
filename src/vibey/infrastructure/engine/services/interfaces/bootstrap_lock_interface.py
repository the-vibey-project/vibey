# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `BootstrapLock` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from contextlib import AbstractAsyncContextManager
from typing import Protocol, runtime_checkable


@runtime_checkable
class BootstrapLockInterface(Protocol):
    def acquire(self) -> bool: ...

    def release(self) -> None: ...

    def hold(self, timeout: float) -> AbstractAsyncContextManager[bool]: ...
