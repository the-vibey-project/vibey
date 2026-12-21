# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `ResumeSupport` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class ResumeSupportInterface(Protocol):
    @staticmethod
    async def resume(thread_id: str | None = ..., last: bool = ..., transport: str = ...) -> object:
        """Resume by explicit thread id (default) or the most recent catalog entry."""
        ...
