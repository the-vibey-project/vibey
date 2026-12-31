# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `PostgresCycleStop` offers; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any, Protocol, runtime_checkable
from uuid import UUID


@runtime_checkable
class PostgresCycleStopInterface(Protocol):
    async def stop(
        self,
        conn: Any,
        project_id: UUID,
        job_ids: Sequence[UUID],
        *,
        reason: str,
        by: str,
    ) -> None:
        """Withdraw every open question and cancel the named jobs, on the caller's
        transaction."""
        ...
