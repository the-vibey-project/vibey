# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class SessionLockInterface(Protocol):
    """Advisory exclusive lock keyed by a run/session/agent identifier.

    The identifier's vocabulary is the caller's (a session id, a thread id,
    an agent id) -- this seam only cares that it is a string key.
    """

    def acquire(self, key: str) -> bool: ...

    def release(self, key: str) -> None: ...
