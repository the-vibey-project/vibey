# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Job` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from datetime import timedelta
from typing import Protocol, runtime_checkable
from uuid import UUID


@runtime_checkable
class JobInterface(Protocol):
    @staticmethod
    def backoff(attempt: int, *, base: timedelta = ..., cap: timedelta = ...) -> timedelta: ...

    @staticmethod
    def idempotency_key(project_id: UUID, cycle: int, kind: str, subject: str) -> str: ...
