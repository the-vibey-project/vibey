# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `ServeLock` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class ServeLockInterface(Protocol):
    def acquire(self) -> bool:
        """True when this process now holds the lock; False when another process does -- still refused after `contention_retries` more tries, so a probe's instant is never taken for a holder. The state directory is made owner-only like the token's, and the file is opened without following a symlink."""
        ...

    def holder(self) -> int | None:
        """The process id the current holder wrote, or None when the file is absent or holds no number. Read without taking the lock."""
        ...

    def held_by(self) -> int | None:
        """Whether a process holds the lock now, asked of the lock itself (never of a pid that may have been reused): None when no process holds it (or it was never made), else the process id the holder wrote -- 0 when it has not written one yet."""
        ...

    def release(self) -> None:
        """Lets go of the lock, its pid emptied first so no later reader takes the next holder for this one; a no-op when this process does not hold it."""
        ...
