# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `PostgresJobReadyNotifier` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from datetime import timedelta
from typing import Protocol, runtime_checkable
from uuid import UUID


@runtime_checkable
class PostgresJobReadyNotifierInterface(Protocol):
    async def connect(self) -> None: ...

    async def close(self) -> None: ...

    async def wait_for_job_ready(self, project_id: UUID | None, *, timeout: timedelta) -> bool: ...
