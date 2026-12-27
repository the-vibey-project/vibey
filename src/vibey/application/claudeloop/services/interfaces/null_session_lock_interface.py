# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `_NullSessionLock` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class NullSessionLockInterface(Protocol):
    def acquire(self, session_id: str) -> bool: ...

    def release(self, session_id: str) -> None: ...
