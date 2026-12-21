# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from vibey.application.claudeloop.services.interfaces.null_session_lock_interface import (
    NullSessionLockInterface,
)


class _NullSessionLock(NullSessionLockInterface):
    def acquire(self, session_id: str) -> bool:
        del session_id
        return True

    def release(self, session_id: str) -> None:
        del session_id
